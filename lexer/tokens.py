"""Définition des types de tokens et de la classe Token pour RailKPI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TokenType(str, Enum):
    """Catégories lexicales reconnues par le lexer RailKPI."""

    ID = "ID"
    NOMBRE = "NOMBRE"
    CHAINE = "CHAINE"
    KEYWORD = "KEYWORD"
    FUNCTION = "FUNCTION"
    OPERATOR = "OPERATOR"
    PUNCTUATION = "PUNCTUATION"
    EOF = "EOF"


KEYWORDS: frozenset[str] = frozenset(
    {
        "ANALYSER",
        "KPI",
        "DEPUIS",
        "VIA",
        "FILTRER",
        "GROUPER_PAR",
        "TRIER_PAR",
        "ET",
        "OU",
        "NON",
        "ASC",
        "DESC",
        "VRAI",
        "FAUX",
        "NULL",
        "DEPART",
        "ARRIVEE",
    }
)

FUNCTIONS: frozenset[str] = frozenset(
    {
        "MOYENNE",
        "SOMME",
        "COMPTER",
        "MIN",
        "MAX",
        "TAUX",
        "RAPPORT",
    }
)

# L'ordre garantit que les opérateurs à plusieurs caractères sont testés avant
# les opérateurs à un seul caractère.
MULTI_CHAR_OPERATORS: tuple[str, ...] = ("<=", ">=", "<>")

SINGLE_CHAR_OPERATORS: frozenset[str] = frozenset(
    {"=", "<", ">", "+", "-", "*", "/"}
)

PUNCTUATION_CHARS: frozenset[str] = frozenset({"(", ")", ",", ";"})


@dataclass(frozen=True)
class Token:
    """Représente une unité lexicale extraite d'un script RailKPI.

    Attributs :
        type : catégorie du token (TokenType).
        value : valeur textuelle du token (mots-clés et fonctions normalisés en majuscules).
        line : numéro de ligne (base 1) dans le script source.
        column : numéro de colonne (base 1) dans le script source.
    """

    type: TokenType
    value: str
    line: int
    column: int

    def __str__(self) -> str:
        """Retourne une représentation lisible du token pour l'affichage et le débogage."""
        return (
            f"Token(type={self.type.value}, value={self.value!r}, "
            f"line={self.line}, column={self.column})"
        )

    def __repr__(self) -> str:
        return str(self)
