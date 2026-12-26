from parser.ast_nodes import KPI, BinaryOp, FunctionCall, Identifier, Literal, Query
from semantic.errors import Erreurs
from semantic.noms import verifier_noms
from semantic.schema_access import AccesSchema
from semantic.schema_demo import DemoSchema
from semantic.typage import verifier_types


def verifier(expression, where=None):
    query = Query(kpis=[KPI("k", expression)], source="circulation", where=where)
    erreurs, acces = Erreurs(), AccesSchema(DemoSchema())
    colonnes = verifier_noms(query, acces, erreurs)
    verifier_types(query, colonnes, acces, erreurs)
    return erreurs.liste


def moyenne(colonne):
    return FunctionCall("MOYENNE", [Identifier(colonne)])


def comparer(colonne, op, valeur, genre):
    return BinaryOp(op, Identifier(colonne), Literal(valeur, genre))


def test_moyenne_valide():
    assert verifier(moyenne("retard_minutes")) == []


def test_taux_et_date_valides():
    taux = FunctionCall("TAUX", [comparer("retard_minutes", ">", 5, "INT")])
    filtre = comparer("date_circulation", ">=", "2026-01-01", "STRING")
    assert verifier(taux, filtre) == []


def test_moyenne_sur_booleen():
    assert len(verifier(moyenne("annule"))) == 1


def test_nombre_compare_a_texte():
    filtre = comparer("retard_minutes", ">", "abc", "STRING")
    assert len(verifier(moyenne("retard_minutes"), filtre)) == 1


def test_kpi_sans_agregat():
    assert len(verifier(Identifier("retard_minutes"))) == 1