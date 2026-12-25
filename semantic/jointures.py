"""Trouve les jointures entre la table source et les autres tables."""

from .contracts import JoinInfo, StationFilterMapping
from .schema_demo import CLES_GARE, COLONNE_NOM_GARE, TABLE_GARE

ALIAS = {"circulation": "c", "ligne": "l", "train": "t", "gare": "g"}
ALIAS_GARE = {"DEPART": "gd", "ARRIVEE": "ga"}


def alias(table):
    return ALIAS.get(table, table)


def chemins(depart, cible, cles, vues=()):
    """Renvoie tous les chemins de depart vers cible."""
    if depart == cible:
        return [[]]
    resultat = []
    for t1, c1, t2, c2 in cles:
        # une clé se parcourt dans les deux sens
        for a, ca, b, cb in ((t1, c1, t2, c2), (t2, c2, t1, c1)):
            if a == depart and b not in vues:
                for suite in chemins(b, cible, cles, vues + (depart,)):
                    resultat.append([(a, ca, b, cb)] + suite)
    return resultat


def trouver_jointures(query, colonnes, acces, erreurs):
    jointures = {}
    filtres_gare = []
    cles = acces.cles_etrangeres()

    for table in dict.fromkeys(colonnes.values()):
        if table == query.source:
            continue
        trouves = chemins(query.source, table, cles)
        if not trouves:
            erreurs.ajouter(f"Aucune jointure entre '{query.source}' et '{table}'", query)
        elif len(trouves) > 1:
            erreurs.ajouter(f"Plusieurs chemins vers '{table}' : précisez le rôle", query)
        else:
            for a, ca, b, cb in trouves[0]:
                jointures[alias(b)] = JoinInfo(b, alias(b), alias(a), ca, alias(b), cb)

    for filtre in query.via:
        cle = CLES_GARE[filtre.role]
        liens = [fk for fk in cles if fk[:3] == (query.source, cle, TABLE_GARE)]
        if not liens:
            erreurs.ajouter(f"VIA {filtre.role} impossible depuis '{query.source}'", filtre)
            continue
        a = ALIAS_GARE[filtre.role]
        jointures[a] = JoinInfo(TABLE_GARE, a, alias(query.source), cle, a, liens[0][3])
        filtres_gare.append(StationFilterMapping(filtre.role, a, COLONNE_NOM_GARE))

    return list(jointures.values()), filtres_gare