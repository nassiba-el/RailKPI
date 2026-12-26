from lexer.lexer import Lexer
from parser.parser import Parser
from semantic.analyseur import analyser
from semantic.schema_demo import DemoSchema
from sql_generator.generator import SQLGenerator


def lancer(kpi, suite=""):
    script = f"ANALYSER KPI k = {kpi} DEPUIS circulation {suite};"
    programme = Parser(Lexer(script).tokenize()).parse()
    return analyser(programme, DemoSchema())


def test_jointure_ligne():
    valide, erreurs = lancer("MOYENNE(retard_minutes)", "GROUPER_PAR nom_ligne")
    assert erreurs == []
    assert "JOIN ligne l" in SQLGenerator().generate(valide).sql


def test_moyenne_sur_booleen():
    valide, erreurs = lancer("MOYENNE(annule)")
    assert valide is None and len(erreurs) == 1


def test_gare_ambigue():
    valide, erreurs = lancer("COMPTER()", "GROUPER_PAR nom_gare")
    assert valide is None and len(erreurs) == 1



def test_taux_sans_condition():
    _, erreurs = lancer("TAUX(retard_minutes)")
    assert len(erreurs) == 1


def test_rapport():
    _, erreurs = lancer("RAPPORT(MOYENNE(retard_minutes), COMPTER())")
    assert erreurs == []
    _, erreurs = lancer("RAPPORT(retard_minutes, COMPTER())")
    assert len(erreurs) == 1


def test_tables_non_reliees():
    schema = DemoSchema()
    schema.foreign_keys = [fk for fk in schema.foreign_keys if fk[2] != "ligne"]
    script = "ANALYSER KPI k = COMPTER() DEPUIS circulation GROUPER_PAR nom_ligne;"
    programme = Parser(Lexer(script).tokenize()).parse()
    _, erreurs = analyser(programme, schema)
    assert len(erreurs) == 1