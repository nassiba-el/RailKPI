from parser.ast_nodes import KPI, FunctionCall, OrderBy, Program, Query
from semantic.analyseur import analyser
from semantic.schema_demo import DemoSchema


def lancer(noms=("total",), **options):
    kpis = [KPI(n, FunctionCall("COMPTER", [])) for n in noms]
    query = Query(kpis=kpis, source="circulation", **options)
    return analyser(Program([query]), DemoSchema())


def test_programme_valide():
    valide, erreurs = lancer(group_by="mois", order_by=OrderBy("total", "DESC"))
    assert erreurs == []
    assert "mois" in valide.queries[0].computed_columns


def test_kpi_en_double():
    valide, erreurs = lancer(noms=("a", "a"))
    assert valide is None and len(erreurs) == 1


def test_tri_inconnu():
    _, erreurs = lancer(order_by=OrderBy("inconnu"))
    assert len(erreurs) == 1