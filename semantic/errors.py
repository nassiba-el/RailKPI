"""Erreurs de l'analyse sémantique."""

from dataclasses import dataclass
from difflib import get_close_matches


@dataclass(frozen=True)
class ErreurSemantique:
    message: str
    line: int = 0
    column: int = 0
    error_type: str = "sémantique"

    def __str__(self):
        if self.line:
            return f"Ligne {self.line}, colonne {self.column} : {self.message}"
        return self.message


class Erreurs:
    """Liste des erreurs trouvées dans un script."""

    def __init__(self):
        self.liste = []

    def ajouter(self, message, noeud=None):
        ligne = getattr(noeud, "line", 0)
        colonne = getattr(noeud, "column", 0)
        self.liste.append(ErreurSemantique(message, ligne, colonne))

    def inconnu(self, genre, nom, noms_connus, noeud=None):
        proches = get_close_matches(nom, noms_connus, n=1)
        conseil = f" (vouliez-vous dire '{proches[0]}' ?)" if proches else ""
        self.ajouter(f"{genre} '{nom}' : nom inconnu{conseil}", noeud)