"""Lecture du schéma par l'analyse sémantique."""

from .schema_demo import preparer_schema

TYPES = {
    "NUM": {"integer", "smallint", "bigint", "numeric", "decimal",
            "real", "double precision"},
    "TEXT": {"varchar", "character varying", "text", "char", "character"},
    "DATE": {"date", "timestamp without time zone",
             "timestamp with time zone"},
    "BOOL": {"boolean"},
}


def type_simple(data_type):
    nom = data_type.lower().split("(")[0].strip()
    for simple, variantes in TYPES.items():
        if nom in variantes:
            return simple
    return "INCONNU"


class AccesSchema:
    def __init__(self, schema):
        self.schema = preparer_schema(schema)

    def table_existe(self, table):
        return self.schema.has_table(table)

    def noms_tables(self):
        return list(self.schema.tables)

    def colonnes(self, table):
        return list(self.schema.get_table(table).columns)

    def type_colonne(self, table, colonne):
        if not self.schema.has_column(table, colonne):
            return None
        col = self.schema.get_table(table).columns[colonne]
        return type_simple(col.data_type)

    def cles_etrangeres(self):
        return self.schema.foreign_keys