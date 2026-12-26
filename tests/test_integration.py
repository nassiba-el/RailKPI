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