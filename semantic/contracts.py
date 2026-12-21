"""Contrats de données partagés pour l'intégration sémantique (Membres 1, 2 et 3).

Ce module NE contient PAS d'analyse sémantique (responsabilité du membre 3)
ni de connexion PostgreSQL (responsabilité du membre 1). Il définit uniquement
les interfaces permettant au générateur SQL (membre 2) de consommer un AST
validé accompagné des informations de schéma et de jointures.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from parser.ast_nodes import Query


@dataclass(frozen=True)
class JoinInfo:
    """Décrit une jointure validée par le module sémantique du membre 3.

    Génère :
        ``<join_type> <table> <alias> ON <right_table>.<right_column> = <left_table>.<left_column>``

    Exemple pour une gare de départ :
        JoinInfo(
            table="gare",
            alias="gd",
            left_table="c",
            left_column="id_gare_depart",
            right_table="gd",
            right_column="id_gare",
        )
        -> JOIN gare gd ON gd.id_gare = c.id_gare_depart
    """

    table: str
    alias: str
    left_table: str
    left_column: str
    right_table: str
    right_column: str
    join_type: Literal["JOIN", "LEFT JOIN", "INNER JOIN"] = "JOIN"


@dataclass(frozen=True)
class StationFilterMapping:
    """Correspondance validée entre un rôle de gare (DEPART/ARRIVEE) et son alias SQL."""

    role: Literal["DEPART", "ARRIVEE"]
    table_alias: str
    column: str


@dataclass(frozen=True)
class ValidatedQuery:
    """Représente une requête RailKPI validée par le module sémantique (membre 3).

    Attributs :
        query : nœud Query issu du parser.
        source_alias : alias SQL attribué à la table source (ex. : 'c').
        allowed_columns : dictionnaire nom_colonne -> référence SQL qualifiée
            (ex. : {'retard_minutes': 'c.retard_minutes'}). Empêche toute injection
            d'identifiant non validé.
        computed_columns : correspondances explicites pour les champs dérivés /
            temporels validés (ex. : {'mois': 'EXTRACT(MONTH FROM c.date_circulation)'}).
        joins : liste ordonnée des jointures validées par le membre 3.
        station_filters : correspondances explicites des rôles DEPART / ARRIVEE
            vers leur alias et colonne (ex. : gd.nom_gare, ga.nom_gare).
        allowed_kpi_names : ensemble des noms KPI autorisés pour ORDER BY.
        is_validated : indicateur confirmant que l'AST a été validé.
        validation_source : origine de la validation ('semantic_module' ou
            'demo_adapter' pour les démonstrations locales sans membre 3).
    """

    query: Query
    source_alias: str
    allowed_columns: dict[str, str] = field(default_factory=dict)
    computed_columns: dict[str, str] = field(default_factory=dict)
    joins: list[JoinInfo] = field(default_factory=list)
    station_filters: list[StationFilterMapping] = field(default_factory=list)
    allowed_kpi_names: set[str] = field(default_factory=set)
    is_validated: bool = True
    validation_source: str = "semantic_module"


@dataclass(frozen=True)
class ValidatedProgram:
    """Programme RailKPI validé contenant une ou plusieurs requêtes validées."""

    queries: list[ValidatedQuery]
    is_validated: bool = True
    validation_source: str = "semantic_module"


@dataclass(frozen=True)
class SchemaColumn:
    """Description minimale d'une colonne de table (fournie par le membre 1)."""

    name: str
    data_type: str
    is_primary_key: bool = False
    is_nullable: bool = True


@dataclass(frozen=True)
class SchemaTable:
    """Description minimale d'une table du schéma relationnel (fournie par le membre 1)."""

    name: str
    columns: dict[str, SchemaColumn] = field(default_factory=dict)


class SchemaContract(Protocol):
    """Protocole minimal attendu pour la classe Schema du membre 1."""

    def has_table(self, table_name: str) -> bool:
        """Retourne True si la table existe dans le schéma."""
        ...

    def get_table(self, table_name: str) -> SchemaTable | None:
        """Retourne la description de la table ou None si absente."""
        ...

    def has_column(self, table_name: str, column_name: str) -> bool:
        """Retourne True si la colonne existe dans la table donnée."""
        ...
