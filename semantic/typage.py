"""Vérifie les types et les agrégats."""

from datetime import date

from parser.ast_nodes import FunctionCall, Identifier, Literal, UnaryOp

ERR = ("ERR", "CONST")
LITTERAUX = {"INT": "NUM", "FLOAT": "NUM", "STRING": "TEXT",
             "BOOL": "BOOL", "NULL": "NULL"}
# fonction : types acceptés pour son argument
AGREGATS = {"SOMME": {"NUM"}, "MOYENNE": {"NUM"}, "TAUX": {"BOOL"},
            "MIN": {"NUM", "DATE"}, "MAX": {"NUM", "DATE"}}


def est_date(noeud):
    if not isinstance(noeud, Literal) or noeud.value_type != "STRING":
        return False
    try:
        date.fromisoformat(noeud.value)
        return True
    except ValueError:
        return False


class Typeur:
    def __init__(self, colonnes, acces, erreurs):
        self.colonnes = colonnes
        self.acces = acces
        self.erreurs = erreurs

    def erreur(self, message, noeud):
        self.erreurs.ajouter(message, noeud)
        return ERR

    def typer(self, noeud):
        """Renvoie (type, niveau)."""
        if isinstance(noeud, Literal):
            return LITTERAUX[noeud.value_type], "CONST"
        if isinstance(noeud, Identifier):
            table = self.colonnes.get(noeud.name)
            if table is None:
                return ERR  # déjà signalé par noms.py
            return self.acces.type_colonne(table, noeud.name), "LIGNE"
        if isinstance(noeud, FunctionCall):
            return self.fonction(noeud)
        if isinstance(noeud, UnaryOp):
            t, niveau = self.typer(noeud.operand)
            if t in ("BOOL", "ERR"):
                return t, niveau
            return self.erreur("NON exige une condition", noeud)
        return self.binaire(noeud)

    def fonction(self, noeud):
        nom = noeud.name.upper()
        args = [self.typer(a) for a in noeud.arguments]
        if any(t == "ERR" for t, _ in args):
            return ERR
        if nom == "COMPTER" and not args:
            return "NUM", "AGREGAT"
        if nom == "RAPPORT" and len(args) == 2:
            if all(t == "NUM" and n != "LIGNE" for t, n in args):
                return "NUM", "AGREGAT"
            return self.erreur("RAPPORT exige deux agrégats numériques", noeud)
        if nom in AGREGATS and len(args) == 1:
            t, niveau = args[0]
            if niveau != "LIGNE":
                return self.erreur(f"{nom} doit porter sur les lignes", noeud)
            if t not in AGREGATS[nom]:
                return self.erreur(f"{nom} impossible sur le type {t}", noeud)
            return (t if nom in ("MIN", "MAX") else "NUM"), "AGREGAT"
        return self.erreur(f"Appel invalide de {nom}", noeud)

    def binaire(self, noeud):
        op = noeud.operator.upper()
        t1, n1 = self.typer(noeud.left)
        t2, n2 = self.typer(noeud.right)
        if "ERR" in (t1, t2):
            return ERR
        if {n1, n2} >= {"LIGNE", "AGREGAT"}:
            return self.erreur("Mélange d'une colonne et d'un agrégat", noeud)
        niveau = next((n for n in ("AGREGAT", "LIGNE") if n in (n1, n2)), "CONST")

        if op in ("ET", "OU"):
            if t1 == t2 == "BOOL":
                return "BOOL", niveau
        elif op in ("+", "-", "*", "/"):
            if t1 == t2 == "NUM":
                return "NUM", niveau
        elif "NULL" in (t1, t2):
            return self.erreur("Une comparaison avec NULL n'est jamais vraie", noeud)
        elif t1 == t2:
            return "BOOL", niveau
        elif {t1, t2} == {"DATE", "TEXT"}:
            if est_date(noeud.left) or est_date(noeud.right):
                return "BOOL", niveau
        return self.erreur(f"'{op}' impossible entre {t1} et {t2}", noeud)


def verifier_types(query, colonnes, acces, erreurs):
    typeur = Typeur(colonnes, acces, erreurs)
    for kpi in query.kpis:
        t, niveau = typeur.typer(kpi.expression)
        if t != "ERR" and niveau != "AGREGAT":
            erreurs.ajouter(f"Le KPI '{kpi.name}' doit être un agrégat", kpi)
    if query.where is not None:
        t, niveau = typeur.typer(query.where)
        if t != "ERR" and (t != "BOOL" or niveau == "AGREGAT"):
            erreurs.ajouter("FILTRER exige une condition sans agrégat", query)