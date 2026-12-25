from parser.ast_nodes import KPI, FunctionCall, Identifier, Query
from semantic.errors import Erreurs
from semantic.noms import verifier_noms
from semantic.schema_access import AccesSchema
from semantic.schema_demo import DemoSchema


def analyser(colonne, group_by=None, source="circulation"):
    kpi = KPI("k", FunctionCall("MOYENNE", [Identifier(colonne)]))
    query = Query(kpis=[kpi], source=source, group_by=group_by)
    erreurs = Erreurs()
    colonnes = verifier_noms(query, AccesSchema(DemoSchema()), erreurs)
    return colonnes, erreurs.liste


def test_valide():
    colonnes, erreurs = analyser("retard_minutes", "nom_ligne")
    assert erreurs == []
    assert colonnes == {"retard_minutes": "circulation", "nom_ligne": "ligne"}


def test_colonne_inconnue():
    _, erreurs = analyser("retard_minute")
    assert len(erreurs) == 1


def test_table_inconnue():
    _, erreurs = analyser("retard_minutes", source="circulations")
    assert len(erreurs) == 1