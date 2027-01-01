from PyQt5.QtCore import QRect, QRegularExpression, QSize, Qt
from PyQt5.QtGui import (
    QColor,
    QFont,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PyQt5.QtWidgets import QPlainTextEdit, QTextEdit, QWidget


class RailKPIHighlighter(QSyntaxHighlighter):
    """Coloration syntaxique pour le langage RailKPI."""

    # Mots-clés connus d'après le sujet + mots-clés courants (à adapter selon votre grammaire)
    KEYWORDS = [
        "TAUX",
        "RAPPORT",
        "VIA",
        "ET",
        "OU",
        "NON",
        "POUR",
        "PAR",
        "TRIER",
        "ASC",
        "DESC",
        "FILTRE",
        "SOMME",
        "MOYENNE",
        "COMPTE",
        "MIN",
        "MAX",
        "AVEC",
        "SUR",
        "KPI",
        "GROUPE",
    ]

    def __init__(self, document):
        super().__init__(document)
        self.rules = []

        # 1. Mots-clés (bleu clair, gras, insensible à la casse)
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#569CD6"))
        keyword_format.setFontWeight(QFont.Bold)
        for word in self.KEYWORDS:
            pattern = QRegularExpression(
                rf"\b{word}\b", QRegularExpression.CaseInsensitiveOption
            )
            self.rules.append((pattern, keyword_format))

        # 2. Nombres (vert clair)
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#B5CEA8"))
        self.rules.append((QRegularExpression(r"\b\d+(\.\d+)?\b"), number_format))

        # 3. Chaînes de caractères '...' ou "..." (orange doux)
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#CE9178"))
        self.rules.append((QRegularExpression(r"'[^']*'"), string_format))
        self.rules.append((QRegularExpression(r'"[^"]*"'), string_format))

        # 4. Commentaires # ... ou -- ... (vert commentaire, italique)
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#6A9955"))
        comment_format.setFontItalic(True)
        self.rules.append((QRegularExpression(r"(#|--).*$"), comment_format))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            match_iter = pattern.globalMatch(text)
            while match_iter.hasNext():
                match = match_iter.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)


class LineNumberArea(QWidget):
    """Marge gauche affichant les numéros de ligne."""

    def __init__(self, editor):
        super().__init__(editor)
        self.code_editor = editor

    def sizeHint(self):
        return QSize(self.code_editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.code_editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    """Éditeur de texte avec numéros de ligne, surbrillance de ligne et coloration syntaxique."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFont(QFont("Courier New", 11))

        self.line_number_area = LineNumberArea(self)
        # Coloration syntaxique branchée sur le document de l'éditeur
        self.highlighter = RailKPIHighlighter(self.document())

        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.cursorPositionChanged.connect(self.highlight_current_line)

        self.update_line_number_area_width(0)
        self.highlight_current_line()

    def go_to_line(self, line, column=1):
        """Déplace le curseur vers la ligne (1-indexée) et la colonne demandées."""
        line = max(1, min(line, self.blockCount()))
        block = self.document().findBlockByNumber(line - 1)
        if not block.isValid():
            return

        col_offset = max(0, min(column - 1, max(0, block.length() - 1)))
        cursor = QTextCursor(block)
        cursor.movePosition(QTextCursor.Right, QTextCursor.MoveAnchor, col_offset)
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()

    def line_number_area_width(self):
        digits = len(str(max(1, self.blockCount())))
        return 12 + self.fontMetrics().horizontalAdvance("9") * digits

    def update_line_number_area_width(self, _):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(
                0, rect.y(), self.line_number_area.width(), rect.height()
            )
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def highlight_current_line(self):
        extra_selections = []
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            selection.format.setBackground(QColor("#2a2d2e"))
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        self.setExtraSelections(extra_selections)

    def line_number_area_paint_event(self, event):
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor("#252526"))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(
            self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        )
        bottom = top + round(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(QColor("#858585"))
                painter.drawText(
                    0,
                    top,
                    self.line_number_area.width() - 6,
                    self.fontMetrics().height(),
                    Qt.AlignRight,
                    str(block_number + 1),
                )
            block = block.next()
            block_number += 1
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
