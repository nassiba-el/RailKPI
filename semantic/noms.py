"""Vérifie que la table source et les colonnes existent."""

from parser.ast_nodes import BinaryOp, FunctionCall, Identifier, UnaryOp

from .schema_demo import COLONNE_DATE


def identifiants(noeud):
    """Renvoie tous les Identifier d'une expression."""
    if isinstance(noeud, Identifier):
        return [noeud]
    if isinstance(noeud, UnaryOp):
        return identifiants(noeud.operand)
    if isinstance(noeud, BinaryOp):
        return identifiants(noeud.left) + identifiants(noeud.right)
    if isinstance(noeud, FunctionCall):
        return [i for a in noeud.arguments for i in identifiants(a)]
    return []


def trouver_table(nom, source, acces, erreurs, noeud):
    """Renvoie la table contenant la colonne, sinon None."""
    if acces.type_colonne(source, nom) is not None:
        return source
    tables = [t for t in acces.noms_tables()
              if acces.type_colonne(t, nom) is not None]
    if len(tables) == 1:
        return tables[0]
    if tables:
        erreurs.ajouter(f"Colonne '{nom}' ambiguë : {', '.join(tables)}", noeud)
    else:
        toutes = [c for t in acces.noms_tables() for c in acces.colonnes(t)]
        erreurs.inconnu("Colonne", nom, toutes, noeud)
    return None


def verifier_noms(query, acces, erreurs):
    """Renvoie un dictionnaire {colonne: table}."""
    if not acces.table_existe(query.source):
        erreurs.inconnu("Table", query.source, acces.noms_tables(), query)
        return {}

    noeuds = [i for k in query.kpis for i in identifiants(k.expression)]
    noeuds += identifiants(query.where)
    references = [(n.name, n) for n in noeuds]

    if query.group_by in ("mois", "annee"):
        if acces.type_colonne(query.source, COLONNE_DATE) != "DATE":
            erreurs.ajouter("'mois' exige une date dans la table source", query)
    elif query.group_by is not None:
        references.append((query.group_by, query))

    colonnes = {}
    for nom, noeud in references:
        table = trouver_table(nom, query.source, acces, erreurs, noeud)
        if table:
            colonnes[nom] = table
    return colonnes