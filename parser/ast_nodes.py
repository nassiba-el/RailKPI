"""Définition des nœuds de l'AST (Abstract Syntax Tree) pour RailKPI.

L'AST représente la structure syntaxique d'un programme RailKPI de manière
indépendante du SQL et de la base de données PostgreSQL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal as TypingLiteral, Union

LiteralValueType = TypingLiteral["INT", "FLOAT", "STRING", "BOOL", "NULL"]


@dataclass(frozen=True)
class Literal:
    """Valeur littérale dans une expression RailKPI.

    Attributs :
        value : valeur Python convertie (int, float, str, bool ou None).
        value_type : type lexical du littéral ('INT', 'FLOAT', 'STRING', 'BOOL', 'NULL').
    """

    value: int | float | str | bool | None
    value_type: LiteralValueType


@dataclass(frozen=True)
class Identifier:
    """Référence à un identifiant (nom de colonne ou de KPI) dans une expression."""

    name: str


@dataclass(frozen=True)
class UnaryOp:
    """Opération unaire (ex. : NON condition)."""

    operator: str
    operand: Expression


@dataclass(frozen=True)
class BinaryOp:
    """Opération binaire (arithmétique, comparaison ou logique)."""

    operator: str
    left: Expression
    right: Expression


@dataclass(frozen=True)
class FunctionCall:
    """Appel à une fonction d'agrégation ou métier RailKPI."""

    name: str
    arguments: list[Expression] = field(default_factory=list)


Expression = Union[Literal, Identifier, UnaryOp, BinaryOp, FunctionCall]


@dataclass(frozen=True)
class StationFilter:
    """Condition de la clause VIA précisant le rôle d'une gare.

    Attributs :
        role : 'DEPART' ou 'ARRIVEE'.
        station : nom de la gare tel que fourni dans le script.
    """

    role: TypingLiteral["DEPART", "ARRIVEE"]
    station: str


@dataclass(frozen=True)
class OrderBy:
    """Clause de tri portant sur un KPI."""

    kpi_name: str
    direction: TypingLiteral["ASC", "DESC"] = "ASC"


@dataclass(frozen=True)
class KPI:
    """Définition d'un indicateur KPI dans la clause ANALYSER."""

    name: str
    expression: Expression


@dataclass(frozen=True)
class Query:
    """Représentation complète d'une requête RailKPI."""

    kpis: list[KPI]
    source: str
    via: list[StationFilter] = field(default_factory=list)
    where: Expression | None = None
    group_by: str | None = None
    order_by: OrderBy | None = None


@dataclass(frozen=True)
class Program:
    """Nœud racine représentant un programme contenant une ou plusieurs requêtes."""

    queries: list[Query]

    def pretty(self) -> str:
        """Retourne une représentation arborescente lisible du programme."""
        return format_ast(self)


def format_ast(node: Any, indent: int = 0) -> str:
    """Formate récursivement un nœud de l'AST sous forme d'arbre textuel."""
    pad = "  " * indent

    if isinstance(node, Program):
        lines = [f"{pad}Program("]
        for query in node.queries:
            lines.append(format_ast(query, indent + 1))
        lines.append(f"{pad})")
        return "\n".join(lines)

    if isinstance(node, Query):
        lines = [f"{pad}Query(source={node.source!r})"]
        lines.append(f"{pad}  kpis:")
        for kpi in node.kpis:
            lines.append(format_ast(kpi, indent + 2))
        if node.via:
            lines.append(f"{pad}  via:")
            for sf in node.via:
                lines.append(format_ast(sf, indent + 2))
        if node.where is not None:
            lines.append(f"{pad}  where:")
            lines.append(format_ast(node.where, indent + 2))
        if node.group_by is not None:
            lines.append(f"{pad}  group_by: {node.group_by!r}")
        if node.order_by is not None:
            lines.append(
                f"{pad}  order_by: OrderBy(kpi_name={node.order_by.kpi_name!r}, "
                f"direction={node.order_by.direction!r})"
            )
        return "\n".join(lines)

    if isinstance(node, KPI):
        return (
            f"{pad}KPI(name={node.name!r})\n"
            f"{format_ast(node.expression, indent + 1)}"
        )

    if isinstance(node, StationFilter):
        return f"{pad}StationFilter(role={node.role!r}, station={node.station!r})"

    if isinstance(node, OrderBy):
        return f"{pad}OrderBy(kpi_name={node.kpi_name!r}, direction={node.direction!r})"

    if isinstance(node, Literal):
        return f"{pad}Literal(value={node.value!r}, type={node.value_type!r})"

    if isinstance(node, Identifier):
        return f"{pad}Identifier(name={node.name!r})"

    if isinstance(node, UnaryOp):
        return (
            f"{pad}UnaryOp(op={node.operator!r})\n"
            f"{format_ast(node.operand, indent + 1)}"
        )

    if isinstance(node, BinaryOp):
        return (
            f"{pad}BinaryOp(op={node.operator!r})\n"
            f"{format_ast(node.left, indent + 1)}\n"
            f"{format_ast(node.right, indent + 1)}"
        )

    if isinstance(node, FunctionCall):
        if not node.arguments:
            return f"{pad}FunctionCall(name={node.name!r}, args=[])"
        args_str = "\n".join(format_ast(arg, indent + 1) for arg in node.arguments)
        return f"{pad}FunctionCall(name={node.name!r})\n{args_str}"

    return f"{pad}{node!r}"
