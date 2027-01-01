import sys
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from editor import CodeEditor


class RailKPIMainWindow(QMainWindow):
    """Fenêtre principale de l'application RailKPI."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("RailKPI — Éditeur et compilateur")
        self.resize(1200, 750)
        self._init_ui()
        self._load_mock_schema()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        # --- Barre supérieure : bouton Compiler / Exécuter ---
        top_bar = QHBoxLayout()
        self.run_button = QPushButton("Compiler / Exécuter")
        self.run_button.clicked.connect(self._on_run_clicked)
        top_bar.addWidget(self.run_button)
        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        # --- Découpage principal (haut : schéma + éditeur + SQL, bas : résultats + erreurs) ---
        vertical_splitter = QSplitter(Qt.Vertical)
        main_layout.addWidget(vertical_splitter)

        # Zone haute : 3 colonnes redimensionnables
        top_splitter = QSplitter(Qt.Horizontal)
        vertical_splitter.addWidget(top_splitter)

        # 1. Explorateur de schéma (gauche)
        schema_panel = QWidget()
        schema_layout = QVBoxLayout(schema_panel)
        schema_layout.setContentsMargins(0, 0, 0, 0)
        schema_layout.addWidget(QLabel("Explorateur de schéma"))
        self.schema_tree = QTreeWidget()
        self.schema_tree.setHeaderLabels(["Tables / Colonnes"])
        schema_layout.addWidget(self.schema_tree)
        top_splitter.addWidget(schema_panel)

        # 2. Éditeur de script RailKPI (centre)
        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.addWidget(QLabel("Éditeur RailKPI"))
        self.editor = CodeEditor()
        self.editor.setPlaceholderText("Écrivez votre script RailKPI ici...")
        editor_layout.addWidget(self.editor)
        top_splitter.addWidget(editor_panel)

        # 3. SQL généré (droite)
        sql_panel = QWidget()
        sql_layout = QVBoxLayout(sql_panel)
        sql_layout.setContentsMargins(0, 0, 0, 0)
        sql_layout.addWidget(QLabel("SQL généré"))
        self.sql_view = QPlainTextEdit()
        self.sql_view.setReadOnly(True)
        self.sql_view.setPlaceholderText("Le code SQL généré apparaîtra ici...")
        sql_layout.addWidget(self.sql_view)
        top_splitter.addWidget(sql_panel)

        top_splitter.setSizes([250, 500, 450])

        # 4 & 5. Zone basse : Résultats et Erreurs (onglets)
        self.bottom_tabs = QTabWidget()
        vertical_splitter.addWidget(self.bottom_tabs)

        # Onglet Erreurs
        self.errors_list = QListWidget()
        self.errors_list.itemClicked.connect(self._on_error_clicked)
        self.bottom_tabs.addTab(self.errors_list, "Erreurs")

        # Onglet Tableau de résultats
        self.results_table = QTableWidget()
        self.results_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.bottom_tabs.addTab(self.results_table, "Tableau de résultats")

        # Onglet Graphique Matplotlib
        chart_container = QWidget()
        chart_layout = QVBoxLayout(chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        self.figure = Figure(figsize=(6, 3.5))
        self.canvas = FigureCanvas(self.figure)
        chart_layout.addWidget(self.canvas)
        self.bottom_tabs.addTab(chart_container, "Graphique")

        vertical_splitter.setSizes([460, 260])

    # --- Méthodes d'affichage (Tâche 3) ---

    def display_schema(self, schema_dict):
        """Affiche les tables et colonnes dans l'explorateur de schéma."""
        self.schema_tree.clear()
        for table_name, columns in schema_dict.items():
            table_item = QTreeWidgetItem([table_name])
            for col in columns:
                # Supporte soit une chaîne "nom_col", soit un tuple ("nom_col", "TYPE")
                label = f"{col[0]} ({col[1]})" if isinstance(col, (tuple, list)) else str(col)
                table_item.addChild(QTreeWidgetItem([label]))
            self.schema_tree.addTopLevelItem(table_item)
        self.schema_tree.expandAll()

    def display_sql(self, sql_text):
        """Affiche la requête SQL générée."""
        self.sql_view.setPlainText(sql_text)

    def display_errors(self, errors):
        """Affiche les erreurs (ligne, colonne, message) et stocke leur position."""
        self.errors_list.clear()
        for err in errors:
            if isinstance(err, (tuple, list)):
                line, col, msg = err[0], err[1], err[2]
            elif isinstance(err, dict):
                line = err.get("ligne", err.get("line", 1))
                col = err.get("colonne", err.get("column", 1))
                msg = err.get("message", str(err))
            else:
                line = getattr(err, "ligne", getattr(err, "line", 1))
                col = getattr(err, "colonne", getattr(err, "column", 1))
                msg = getattr(err, "message", str(err))

            item = QListWidgetItem(f"Ligne {line}, Col {col} : {msg}")
            item.setData(Qt.UserRole, (int(line), int(col)))
            self.errors_list.addItem(item)

    def _on_error_clicked(self, item):
        """Positionne le curseur dans l'éditeur sur la ligne de l'erreur cliquée."""
        data = item.data(Qt.UserRole)
        if data:
            line, col = data
            self.editor.go_to_line(line, col)

    def display_results(self, columns, rows):
        """Remplit le tableau de résultats et trace le graphique Matplotlib."""
        self.results_table.clear()
        self.results_table.setColumnCount(len(columns))
        self.results_table.setHorizontalHeaderLabels(columns)
        self.results_table.setRowCount(len(rows))

        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                self.results_table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))

        self.results_table.resizeColumnsToContents()
        self.display_chart(columns, rows)

    def display_chart(self, columns, rows):
        """Trace un diagramme en barres à partir des résultats."""
        self.figure.clear()
        ax = self.figure.add_subplot(111)

        if not rows or len(columns) < 2:
            ax.text(0.5, 0.5, "Aucune donnée à afficher", ha="center", va="center")
            self.canvas.draw()
            return

        # Axe X : première colonne (catégories) ; Axe Y : première colonne numérique
        labels = [str(row[0]) for row in rows]
        y_col_idx = 1
        for idx in range(1, len(columns)):
            if all(isinstance(row[idx], (int, float)) for row in rows if row[idx] is not None):
                y_col_idx = idx
                break

        values = [float(row[y_col_idx]) if row[y_col_idx] is not None else 0.0 for row in rows]

        ax.bar(labels, values, color="#4C8BF5")
        ax.set_xlabel(columns[0])
        ax.set_ylabel(columns[y_col_idx])
        ax.set_title(f"{columns[y_col_idx]} par {columns[0]}")
        ax.tick_params(axis="x", rotation=20)
        self.figure.tight_layout()
        self.canvas.draw()

    # --- Données d'exemple temporaires ---

    def _load_mock_schema(self):
        """Schéma d'exemple en attendant le module du Membre 1."""
        mock_schema = {
            "ligne": [("id_ligne", "INT"), ("nom_ligne", "VARCHAR")],
            "gare": [("id_gare", "INT"), ("nom_gare", "VARCHAR"), ("ville", "VARCHAR")],
            "train": [("id_train", "INT"), ("numero", "VARCHAR"), ("type_train", "VARCHAR")],
            "circulation": [
                ("id_circ", "INT"),
                ("id_ligne", "INT"),
                ("id_train", "INT"),
                ("retard_min", "INT"),
                ("annule", "BOOLEAN"),
            ],
        }
        self.display_schema(mock_schema)

    def _on_run_clicked(self):
        """Simulation temporaire pour tester l'affichage et les erreurs cliquables."""
        script = self.editor.toPlainText()
        if not script.strip() or "ERREUR" in script.upper():
            mock_errors = [
                (1, 5, "Table 'lignes' inconnue. Vouliez-vous dire 'ligne' ?"),
                (3, 12, "Colonne 'retards' introuvable dans 'circulation'."),
            ]
            self.display_errors(mock_errors)
            self.bottom_tabs.setCurrentIndex(0)  # Affiche l'onglet Erreurs
            return

        mock_sql = (
            "SELECT l.nom_ligne,\n"
            "       ROUND(100.0 * SUM(CASE WHEN c.retard_min > 5 THEN 1 ELSE 0 END) / COUNT(*), 2) AS taux_retard\n"
            "FROM circulation c\n"
            "JOIN ligne l ON c.id_ligne = l.id_ligne\n"
            "GROUP BY l.nom_ligne\n"
            "ORDER BY taux_retard DESC;"
        )
        mock_columns = ["nom_ligne", "taux_retard"]
        mock_rows = [
            ("Paris - Lyon", 12.5),
            ("Paris - Lille", 8.2),
            ("Lyon - Marseille", 15.0),
            ("Bordeaux - Toulouse", 5.4),
        ]

        self.errors_list.clear()
        self.display_sql(mock_sql)
        self.display_results(mock_columns, mock_rows)
        self.bottom_tabs.setCurrentIndex(1)  # Affiche le tableau de résultats


def main():
    app = QApplication(sys.argv)
    window = RailKPIMainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
