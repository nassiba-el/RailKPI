"""Faux schéma, en attendant la classe Schema du membre 1."""

from .contracts import SchemaColumn, SchemaTable


def _table(name, **columns):
    return SchemaTable(name, {c: SchemaColumn(c, t) for c, t in columns.items()})


class DemoSchema:
    def __init__(self):
        tables = [
            _table("circulation", id_circulation="INTEGER", id_train="INTEGER",
                   id_ligne="INTEGER", id_gare_depart="INTEGER",
                   id_gare_arrivee="INTEGER", date_circulation="DATE",
                   retard_minutes="INTEGER", annule="BOOLEAN"),
            _table("ligne", id_ligne="INTEGER", nom_ligne="VARCHAR",
                   origine="VARCHAR", destination="VARCHAR"),
            _table("gare", id_gare="INTEGER", nom_gare="VARCHAR", ville="VARCHAR"),
            _table("train", id_train="INTEGER", numero_train="VARCHAR",
                   type_train="VARCHAR"),
        ]
        self.tables = {t.name: t for t in tables}
        # (table source, colonne, table cible, colonne)
        self.foreign_keys = [
            ("circulation", "id_train", "train", "id_train"),
            ("circulation", "id_ligne", "ligne", "id_ligne"),
            ("circulation", "id_gare_depart", "gare", "id_gare"),
            ("circulation", "id_gare_arrivee", "gare", "id_gare"),
        ]

    def has_table(self, table_name):
        return table_name in self.tables

    def get_table(self, table_name):
        return self.tables.get(table_name)

    def has_column(self, table_name, column_name):
        table = self.get_table(table_name)
        return table is not None and column_name in table.columns
    
# Colonne utilisée par le champ virtuel "mois"
COLONNE_DATE = "date_circulation"
def preparer_schema(schema):
    """SEUL endroit à modifier : traduit le Schema du membre 1 au format de DemoSchema."""
    return schema

# Noms utilisés par la clause VIA
TABLE_GARE = "gare"
COLONNE_NOM_GARE = "nom_gare"
CLES_GARE = {"DEPART": "id_gare_depart", "ARRIVEE": "id_gare_arrivee"}