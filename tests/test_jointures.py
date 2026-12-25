from parser.ast_nodes import Query, StationFilter
from semantic.errors import Erreurs
from semantic.jointures import trouver_jointures
from semantic.schema_access import AccesSchema
from semantic.schema_demo import DemoSchema


def joindre(colonnes, via=()):
    query = Query(kpis=[], source="circulation", via=list(via))
    erreurs = Erreurs()
    jointures, _ = trouver_jointures(query, colonnes, AccesSchema(DemoSchema()), erreurs)
    return jointures, erreurs.liste


def test_ligne():
    jointures, erreurs = joindre({"nom_ligne": "ligne"})
    assert erreurs == []
    assert jointures[0].alias == "l"


def test_gare_ambigue():
    _, erreurs = joindre({"nom_gare": "gare"})
    assert len(erreurs) == 1


def test_via():
    via = [StationFilter("DEPART", "Rabat"), StationFilter("ARRIVEE", "Casa Voyageurs")]
    jointures, erreurs = joindre({}, via)
    assert erreurs == []
    assert [j.alias for j in jointures] == ["gd", "ga"]