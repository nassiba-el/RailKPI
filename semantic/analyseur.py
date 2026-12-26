"""Point d'entrée de l'analyse sémantique."""

from .contracts import ValidatedProgram, ValidatedQuery
from .errors import Erreurs
from .jointures import alias, trouver_jointures
from .noms import verifier_noms
from .schema_access import AccesSchema
from .schema_demo import COLONNE_DATE
from .typage import verifier_types


def verifier_kpis(query, erreurs):
    noms = set()
    for kpi in query.kpis:
        if kpi.name in noms:
            erreurs.ajouter(f"KPI '{kpi.name}' déjà défini", kpi)
        noms.add(kpi.name)
    tri = query.order_by
    if tri and tri.kpi_name not in noms:
        erreurs.inconnu("KPI de tri", tri.kpi_name, list(noms), tri)
    return noms


def analyser_requete(query, acces, erreurs):
    noms_kpi = verifier_kpis(query, erreurs)
    colonnes = verifier_noms(query, acces, erreurs)
    if not acces.table_existe(query.source):
        return None
    verifier_types(query, colonnes, acces, erreurs)
    jointures, gares = trouver_jointures(query, colonnes, acces, erreurs)

    source = alias(query.source)
    calculees = {}
    parties = {"mois": "MONTH", "annee": "YEAR"}
    if query.group_by in parties:
        calculees[query.group_by] = (
            f"EXTRACT({parties[query.group_by]} FROM {source}.{COLONNE_DATE})")

    return ValidatedQuery(
        query=query,
        source_alias=source,
        allowed_columns={c: f"{alias(t)}.{c}" for c, t in colonnes.items()},
        computed_columns=calculees,
        joins=jointures,
        station_filters=gares,
        allowed_kpi_names=noms_kpi,
    )


def analyser(programme, schema):
    """Renvoie (ValidatedProgram ou None, liste d'erreurs)."""
    acces, erreurs = AccesSchema(schema), Erreurs()
    requetes = [analyser_requete(q, acces, erreurs) for q in programme.queries]
    if erreurs.liste:
        return None, erreurs.liste
    return ValidatedProgram(requetes), []