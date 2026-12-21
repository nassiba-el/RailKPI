"""Générateur SQL PostgreSQL sécurisé à partir d'un AST RailKPI validé.

Transforme un ``ValidatedQuery`` ou un ``ValidatedProgram`` (contrat fourni par
le module sémantique du membre 3) en requête SQL PostgreSQL accompagnée de ses
paramètres séparés compatibles avec psycopg2 (placeholders ``%s``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from parser.ast_nodes import (
    BinaryOp,
    Expression,
    FunctionCall,
    Identifier,
    Literal,
    StationFilter,
    UnaryOp,
)
from semantic.contracts import (
    JoinInfo,
    StationFilterMapping,
    ValidatedProgram,
    ValidatedQuery,
)

# Motif strict autorisé pour tout identifiant SQL (table, alias, colonne, KPI).
_SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Correspondance opérateurs RailKPI -> SQL.
_LOGICAL_OPERATORS: dict[str, str] = {
    "ET": "AND",
    "OU": "OR",
}

# Priorité des opérateurs (du plus faible au plus fort) pour émettre le minimum
# de parenthèses nécessaires tout en respectant strictement la sémantique.
_OPERATOR_PRECEDENCE: dict[str, int] = {
    "OU": 1,
    "ET": 2,
    "NON": 3,
    "=": 4,
    "<>": 4,
    "<": 4,
    ">": 4,
    "<=": 4,
    ">=": 4,
    "+": 5,
    "-": 5,
    "*": 6,
    "/": 6,
}

# Fonctions d'agrégation simples 1-à-1 avec PostgreSQL.
_SIMPLE_AGGREGATES: dict[str, str] = {
    "MOYENNE": "AVG",
    "SOMME": "SUM",
    "MIN": "MIN",
    "MAX": "MAX",
}

# Alias conventionnels utilisés pour les rôles de gares si les jointures
# validées les exposent.
_DEFAULT_STATION_ALIASES: dict[str, str] = {
    "DEPART": "gd",
    "ARRIVEE": "ga",
}


class SQLGenerationError(Exception):
    """Exception levée lorsqu'un AST validé ne peut pas être traduit en SQL sûr."""


@dataclass(frozen=True)
class SQLResult:
    """Résultat de la génération SQL : requête paramétrée et tuple des valeurs."""

    sql: str
    params: tuple[Any, ...]


class SQLGenerator:
    """Traduit un AST RailKPI validé en SQL PostgreSQL paramétré pour psycopg2."""

    def generate(self, validated_ast: ValidatedProgram | ValidatedQuery) -> SQLResult:
        """Génère le SQL PostgreSQL et ses paramètres pour un programme ou une requête.

        Les paramètres sont garantis dans l'ordre exact d'apparition des ``%s``
        dans la requête SQL générée.
        """
        if isinstance(validated_ast, ValidatedQuery):
            return self._generate_query(validated_ast)

        if isinstance(validated_ast, ValidatedProgram):
            if not validated_ast.is_validated:
                raise SQLGenerationError(
                    "Impossible de générer du SQL : le programme n'est pas marqué comme validé."
                )
            if not validated_ast.queries:
                raise SQLGenerationError(
                    "Impossible de générer du SQL : le programme ne contient aucune requête."
                )
            results = self.generate_all(validated_ast)
            combined_sql = ";\n\n".join(res.sql for res in results)
            combined_params: list[Any] = []
            for res in results:
                combined_params.extend(res.params)
            return SQLResult(sql=combined_sql, params=tuple(combined_params))

        raise SQLGenerationError(
            "Entrée invalide : SQLGenerator attend un ValidatedProgram ou un "
            "ValidatedQuery (AST validé par le membre 3)."
        )

    def generate_all(self, validated_program: ValidatedProgram) -> list[SQLResult]:
        """Génère un ``SQLResult`` distinct pour chaque requête du programme validé."""
        if not validated_program.is_validated:
            raise SQLGenerationError(
                "Impossible de générer du SQL : le programme n'est pas marqué comme validé."
            )
        return [self._generate_query(vq) for vq in validated_program.queries]

    # ------------------------------------------------------------------
    # Validation stricte des identifiants SQL
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_identifier(name: str, kind: str) -> str:
        """Vérifie qu'un identifiant SQL respecte la syntaxe sûre attendue."""
        if not isinstance(name, str) or not _SAFE_IDENTIFIER_RE.match(name):
            raise SQLGenerationError(
                f"Identifiant SQL invalide ou non sécurisé pour {kind} : {name!r}."
            )
        return name

    def _validate_qualified_ref(self, ref: str, kind: str) -> str:
        """Valide une référence 'colonne' ou 'alias.colonne'."""
        parts = ref.split(".")
        if len(parts) == 1:
            return self._validate_identifier(parts[0], kind)
        if len(parts) == 2:
            alias = self._validate_identifier(parts[0], f"alias de {kind}")
            col = self._validate_identifier(parts[1], kind)
            return f"{alias}.{col}"
        raise SQLGenerationError(
            f"Référence SQL qualifiée invalide pour {kind} : {ref!r}."
        )

    def _resolve_identifier(self, name: str, vq: ValidatedQuery) -> str:
        """Résout un identifiant RailKPI en référence SQL validée."""
        if name in vq.computed_columns:
            return vq.computed_columns[name]
        if name in vq.allowed_columns:
            return self._validate_qualified_ref(
                vq.allowed_columns[name], f"colonne '{name}'"
            )
        raise SQLGenerationError(
            f"Colonne ou identifiant non autorisé/non validé : '{name}'. "
            "L'analyse sémantique (membre 3) doit déclarer tous les identifiants."
        )

    def _resolve_group_expression(self, group_by: str, vq: ValidatedQuery) -> str:
        """Résout l'expression SQL associée à GROUPER_PAR."""
        self._validate_identifier(group_by, "GROUPER_PAR")
        if group_by in vq.computed_columns:
            return vq.computed_columns[group_by]
        if group_by in vq.allowed_columns:
            return self._validate_qualified_ref(
                vq.allowed_columns[group_by], f"colonne de regroupement '{group_by}'"
            )
        raise SQLGenerationError(
            f"Champ de regroupement non défini dans le contrat validé : '{group_by}'."
        )

    # ------------------------------------------------------------------
    # Construction complète d'une requête SQL
    # ------------------------------------------------------------------

    def _generate_query(self, vq: ValidatedQuery) -> SQLResult:
        """Assemble les clauses SELECT, FROM, JOIN, WHERE, GROUP BY et ORDER BY."""
        if not vq.is_validated:
            raise SQLGenerationError(
                "Impossible de générer du SQL à partir d'un AST non validé."
            )

        query = vq.query
        params: list[Any] = []

        source_table = self._validate_identifier(query.source, "table source")
        source_alias = self._validate_identifier(vq.source_alias, "alias source")

        # 1. Clause SELECT (ordre d'évaluation des paramètres : SELECT avant WHERE)
        select_items: list[str] = []
        group_expr: str | None = None
        if query.group_by is not None:
            group_expr = self._resolve_group_expression(query.group_by, vq)
            group_alias = self._validate_identifier(query.group_by, "alias GROUPER_PAR")
            select_items.append(f"{group_expr} AS {group_alias}")

        kpi_names: set[str] = set()
        for kpi in query.kpis:
            kpi_alias = self._validate_identifier(kpi.name, "alias KPI")
            kpi_names.add(kpi_alias)
            expr_sql = self._compile_expression(kpi.expression, vq, params)
            select_items.append(f"{expr_sql} AS {kpi_alias}")

        select_clause = "SELECT\n    " + ",\n    ".join(select_items)

        # 2. Clause FROM
        from_clause = f"FROM {source_table} {source_alias}"

        # 3. Clauses JOIN (fournies exclusivement par le membre 3)
        join_lines = [self._build_join_clause(join) for join in vq.joins]

        # 4. Clause WHERE combinant VIA et FILTRER sans jamais dupliquer WHERE
        where_conditions: list[str] = []
        for sf in query.via:
            where_conditions.append(self._compile_station_filter(sf, vq, params))

        if query.where is not None:
            filter_sql = self._compile_expression(query.where, vq, params)
            # Protège la priorité lorsque des conditions VIA et un OU coexistent.
            if (
                where_conditions
                and isinstance(query.where, BinaryOp)
                and query.where.operator == "OU"
            ):
                filter_sql = f"({filter_sql})"
            where_conditions.append(filter_sql)

        clauses: list[str] = [select_clause, from_clause]
        clauses.extend(join_lines)

        if where_conditions:
            clauses.append("WHERE " + "\n  AND ".join(where_conditions))

        # 5. Clause GROUP BY
        if group_expr is not None:
            clauses.append(f"GROUP BY {group_expr}")

        # 6. Clause ORDER BY
        if query.order_by is not None:
            order_kpi = self._validate_identifier(query.order_by.kpi_name, "TRIER_PAR")
            allowed_order = vq.allowed_kpi_names or kpi_names
            if order_kpi not in allowed_order:
                raise SQLGenerationError(
                    f"KPI de tri non autorisé ou inexistant : '{order_kpi}'."
                )
            direction = query.order_by.direction.upper()
            if direction not in ("ASC", "DESC"):
                raise SQLGenerationError(
                    f"Direction de tri invalide : {direction!r}."
                )
            clauses.append(f"ORDER BY {order_kpi} {direction}")

        return SQLResult(sql="\n".join(clauses), params=tuple(params))

    def _build_join_clause(self, join: JoinInfo) -> str:
        """Construit une clause JOIN validée sans inventer de chemin."""
        if join.join_type not in ("JOIN", "LEFT JOIN", "INNER JOIN"):
            raise SQLGenerationError(
                f"Type de jointure non supporté : {join.join_type!r}."
            )
        table = self._validate_identifier(join.table, "table de jointure")
        alias = self._validate_identifier(join.alias, "alias de jointure")
        left_table = self._validate_identifier(join.left_table, "table gauche")
        left_col = self._validate_identifier(join.left_column, "colonne gauche")
        right_table = self._validate_identifier(join.right_table, "table droite")
        right_col = self._validate_identifier(join.right_column, "colonne droite")

        return (
            f"{join.join_type} {table} {alias} "
            f"ON {right_table}.{right_col} = {left_table}.{left_col}"
        )

    def _resolve_station_mapping(
        self, role: str, vq: ValidatedQuery
    ) -> StationFilterMapping:
        """Retrouve la correspondance validée pour une gare DEPART ou ARRIVEE."""
        for mapping in vq.station_filters:
            if mapping.role == role:
                return mapping

        # Fallback contrôlé : uniquement si le membre 3 a explicitement fourni la
        # jointure portant l'alias conventionnel 'gd' ou 'ga'.
        expected_alias = _DEFAULT_STATION_ALIASES.get(role)
        if expected_alias is not None and any(
            j.alias == expected_alias for j in vq.joins
        ):
            return StationFilterMapping(
                role="DEPART" if role == "DEPART" else "ARRIVEE",
                table_alias=expected_alias,
                column="nom_gare",
            )

        raise SQLGenerationError(
            f"Aucune jointure validée n'est disponible pour la gare de rôle '{role}'. "
            "Le générateur SQL n'invente pas de chemin de jointure."
        )

    def _compile_station_filter(
        self, sf: StationFilter, vq: ValidatedQuery, params: list[Any]
    ) -> str:
        """Compile une condition VIA DEPART/ARRIVEE avec valeur paramétrée."""
        mapping = self._resolve_station_mapping(sf.role, vq)
        alias = self._validate_identifier(mapping.table_alias, "alias de gare")
        col = self._validate_identifier(mapping.column, "colonne de gare")
        params.append(sf.station)
        return f"{alias}.{col} = %s"

    # ------------------------------------------------------------------
    # Compilation des expressions
    # ------------------------------------------------------------------

    def _compile_expression(
        self,
        node: Expression,
        vq: ValidatedQuery,
        params: list[Any],
        parent_precedence: int = 0,
        is_right_child: bool = False,
        parent_op: str | None = None,
    ) -> str:
        """Compile récursivement un nœud d'expression en SQL paramétré."""
        if isinstance(node, Literal):
            if node.value_type == "NULL":
                return "NULL"
            params.append(node.value)
            return "%s"

        if isinstance(node, Identifier):
            return self._resolve_identifier(node.name, vq)

        if isinstance(node, UnaryOp):
            if node.operator != "NON":
                raise SQLGenerationError(
                    f"Opérateur unaire non supporté : {node.operator!r}."
                )
            my_prec = _OPERATOR_PRECEDENCE["NON"]
            operand_sql = self._compile_expression(
                node.operand, vq, params, parent_precedence=my_prec
            )
            sql = f"NOT {operand_sql}"
            if parent_precedence > my_prec:
                return f"({sql})"
            return sql

        if isinstance(node, BinaryOp):
            return self._compile_binary_op(
                node,
                vq,
                params,
                parent_precedence=parent_precedence,
                is_right_child=is_right_child,
                parent_op=parent_op,
            )

        if isinstance(node, FunctionCall):
            return self._compile_function_call(node, vq, params)

        raise SQLGenerationError(
            f"Type de nœud d'expression non supporté : {type(node).__name__}."
        )

    def _compile_binary_op(
        self,
        node: BinaryOp,
        vq: ValidatedQuery,
        params: list[Any],
        parent_precedence: int,
        is_right_child: bool,
        parent_op: str | None,
    ) -> str:
        """Compile une opération binaire en préservant la priorité et IS NULL."""
        op = node.operator
        if op not in _OPERATOR_PRECEDENCE:
            raise SQLGenerationError(f"Opérateur binaire non supporté : {op!r}.")

        my_prec = _OPERATOR_PRECEDENCE[op]

        # Gestion idiomatique PostgreSQL de = NULL / <> NULL.
        if (
            op in ("=", "<>")
            and isinstance(node.right, Literal)
            and node.right.value_type == "NULL"
        ):
            left_sql = self._compile_expression(
                node.left, vq, params, parent_precedence=my_prec
            )
            sql = f"{left_sql} IS NULL" if op == "=" else f"{left_sql} IS NOT NULL"
            return f"({sql})" if parent_precedence > my_prec else sql

        left_sql = self._compile_expression(
            node.left,
            vq,
            params,
            parent_precedence=my_prec,
            is_right_child=False,
            parent_op=op,
        )
        right_sql = self._compile_expression(
            node.right,
            vq,
            params,
            parent_precedence=my_prec,
            is_right_child=True,
            parent_op=op,
        )

        sql_op = _LOGICAL_OPERATORS.get(op, op)
        sql = f"{left_sql} {sql_op} {right_sql}"

        need_parens = parent_precedence > my_prec
        if (
            not need_parens
            and is_right_child
            and parent_op in ("-", "/")
            and parent_precedence == my_prec
        ):
            need_parens = True

        return f"({sql})" if need_parens else sql

    def _compile_function_call(
        self,
        node: FunctionCall,
        vq: ValidatedQuery,
        params: list[Any],
    ) -> str:
        """Compile une fonction métier ou d'agrégation RailKPI en SQL PostgreSQL."""
        name = node.name.upper()

        if name == "COMPTER":
            if node.arguments:
                raise SQLGenerationError("La fonction COMPTER() ne prend aucun argument.")
            return "COUNT(*)"

        if name in _SIMPLE_AGGREGATES:
            if len(node.arguments) != 1:
                raise SQLGenerationError(
                    f"La fonction {name} attend exactement 1 argument."
                )
            sql_fn = _SIMPLE_AGGREGATES[name]
            arg_sql = self._compile_expression(node.arguments[0], vq, params)
            return f"{sql_fn}({arg_sql})"

        if name == "TAUX":
            if len(node.arguments) != 1:
                raise SQLGenerationError(
                    "La fonction TAUX attend exactement 1 condition."
                )
            condition_sql = self._compile_expression(node.arguments[0], vq, params)
            return (
                f"100.0 * COUNT(*) FILTER (WHERE {condition_sql}) "
                "/ NULLIF(COUNT(*), 0)"
            )

        if name == "RAPPORT":
            if len(node.arguments) != 2:
                raise SQLGenerationError(
                    "La fonction RAPPORT attend exactement 2 arguments."
                )
            left_sql = self._compile_expression(node.arguments[0], vq, params)
            right_sql = self._compile_expression(node.arguments[1], vq, params)
            # Préserve la division décimale et protège contre la division par zéro.
            if isinstance(node.arguments[0], BinaryOp):
                left_wrapped = f"({left_sql})"
            else:
                left_wrapped = left_sql
            return f"1.0 * {left_wrapped} / NULLIF({right_sql}, 0)"

        raise SQLGenerationError(f"Fonction RailKPI non supportée : '{node.name}'.")
