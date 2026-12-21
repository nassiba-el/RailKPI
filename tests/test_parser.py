"""Tests unitaires de l'analyseur syntaxique (Parser) RailKPI."""

from __future__ import annotations

import pytest

from lexer.lexer import Lexer
from parser.ast_nodes import (
    BinaryOp,
    FunctionCall,
    Identifier,
    Literal,
    OrderBy,
    Program,
    StationFilter,
    UnaryOp,
)
from parser.parser import Parser, RailKPISyntaxError


def parse_script(script: str) -> Program:
    """Utilitaire de test : enchaîne Lexer -> Parser."""
    return Parser(Lexer(script).tokenize()).parse()


def test_simple_query() -> None:
    program = parse_script(
        "ANALYSER KPI retard_moyen = MOYENNE(retard_minutes) DEPUIS circulation;"
    )
    assert len(program.queries) == 1
    q = program.queries[0]
    assert q.source == "circulation"
    assert len(q.kpis) == 1
    assert q.kpis[0].name == "retard_moyen"
    assert q.kpis[0].expression == FunctionCall(
        name="MOYENNE", arguments=[Identifier("retard_minutes")]
    )
    assert q.via == []
    assert q.where is None
    assert q.group_by is None
    assert q.order_by is None


def test_multiple_kpis_and_functions() -> None:
    script = """
    ANALYSER
        KPI moy = MOYENNE(retard_minutes),
        KPI total = SOMME(retard_minutes),
        KPI nb = COMPTER(),
        KPI mini = MIN(retard_minutes),
        KPI maxi = MAX(retard_minutes),
        KPI tx = TAUX(retard_minutes > 5),
        KPI ratio = RAPPORT(SOMME(retard_minutes), COMPTER())
    DEPUIS circulation;
    """
    q = parse_script(script).queries[0]
    assert [k.name for k in q.kpis] == [
        "moy",
        "total",
        "nb",
        "mini",
        "maxi",
        "tx",
        "ratio",
    ]
    assert q.kpis[0].expression == FunctionCall("MOYENNE", [Identifier("retard_minutes")])
    assert q.kpis[1].expression == FunctionCall("SOMME", [Identifier("retard_minutes")])
    assert q.kpis[2].expression == FunctionCall("COMPTER", [])
    assert q.kpis[3].expression == FunctionCall("MIN", [Identifier("retard_minutes")])
    assert q.kpis[4].expression == FunctionCall("MAX", [Identifier("retard_minutes")])
    assert isinstance(q.kpis[5].expression, FunctionCall)
    assert q.kpis[5].expression.name == "TAUX"
    assert isinstance(q.kpis[6].expression, FunctionCall)
    assert q.kpis[6].expression.name == "RAPPORT"
    assert len(q.kpis[6].expression.arguments) == 2


def test_via_depart_only() -> None:
    q = parse_script(
        'ANALYSER KPI n = COMPTER() DEPUIS circulation VIA DEPART("Rabat");'
    ).queries[0]
    assert q.via == [StationFilter(role="DEPART", station="Rabat")]


def test_via_arrivee_only() -> None:
    q = parse_script(
        'ANALYSER KPI n = COMPTER() DEPUIS circulation VIA ARRIVEE("Casa Voyageurs");'
    ).queries[0]
    assert q.via == [StationFilter(role="ARRIVEE", station="Casa Voyageurs")]


def test_via_multiple_conditions() -> None:
    q = parse_script(
        'ANALYSER KPI n = COMPTER() DEPUIS circulation '
        'VIA DEPART("Rabat") ET ARRIVEE("Casa Voyageurs");'
    ).queries[0]
    assert q.via == [
        StationFilter(role="DEPART", station="Rabat"),
        StationFilter(role="ARRIVEE", station="Casa Voyageurs"),
    ]


def test_filter_group_and_order_clauses() -> None:
    script = """
    ANALYSER
        KPI retard_moyen = MOYENNE(retard_minutes),
        KPI taux_retard = TAUX(retard_minutes > 5)
    DEPUIS circulation
    FILTRER date_circulation >= "2026-01-01"
    GROUPER_PAR mois
    TRIER_PAR retard_moyen DESC;
    """
    q = parse_script(script).queries[0]
    assert q.where == BinaryOp(
        ">=", Identifier("date_circulation"), Literal("2026-01-01", "STRING")
    )
    assert q.group_by == "mois"
    assert q.order_by == OrderBy(kpi_name="retard_moyen", direction="DESC")


def test_order_by_default_direction_is_asc() -> None:
    q = parse_script(
        "ANALYSER KPI nb = COMPTER() DEPUIS circulation TRIER_PAR nb;"
    ).queries[0]
    assert q.order_by == OrderBy(kpi_name="nb", direction="ASC")


def test_multiple_queries_separated_by_semicolon() -> None:
    script = """
    ANALYSER KPI a = COMPTER() DEPUIS circulation;
    ANALYSER KPI b = MAX(retard_minutes) DEPUIS circulation
    """
    program = parse_script(script)
    assert len(program.queries) == 2
    assert program.queries[0].kpis[0].name == "a"
    assert program.queries[1].kpis[0].name == "b"


def test_precedence_and_over_or() -> None:
    script = """
    ANALYSER KPI nombre_retards = COMPTER()
    DEPUIS circulation
    FILTRER retard_minutes > 5 ET annule = FAUX OU retard_minutes > 30;
    """
    where = parse_script(script).queries[0].where
    assert isinstance(where, BinaryOp)
    assert where.operator == "OU"
    assert isinstance(where.left, BinaryOp)
    assert where.left.operator == "ET"
    assert where.right == BinaryOp(">", Identifier("retard_minutes"), Literal(30, "INT"))


def test_parentheses_override_precedence() -> None:
    script = """
    ANALYSER KPI nombre_retards = COMPTER()
    DEPUIS circulation
    FILTRER retard_minutes > 5 ET (annule = VRAI OU retard_minutes > 30);
    """
    where = parse_script(script).queries[0].where
    assert isinstance(where, BinaryOp)
    assert where.operator == "ET"
    assert isinstance(where.right, BinaryOp)
    assert where.right.operator == "OU"


def test_unary_not_operator() -> None:
    script = """
    ANALYSER KPI nb = COMPTER()
    DEPUIS circulation
    FILTRER NON annule = VRAI ET NON (retard_minutes < 5);
    """
    where = parse_script(script).queries[0].where
    assert isinstance(where, BinaryOp)
    assert where.operator == "ET"
    assert isinstance(where.left, UnaryOp)
    assert where.left.operator == "NON"
    assert isinstance(where.right, UnaryOp)
    assert where.right.operator == "NON"


def test_arithmetic_precedence() -> None:
    script = "ANALYSER KPI score = 2 + 3 * 4 DEPUIS circulation;"
    expr = parse_script(script).queries[0].kpis[0].expression
    assert expr == BinaryOp(
        "+",
        Literal(2, "INT"),
        BinaryOp("*", Literal(3, "INT"), Literal(4, "INT")),
    )


def test_error_missing_depuis() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script("ANALYSER KPI nb = COMPTER();")
    assert "DEPUIS" in exc_info.value.message


def test_error_missing_kpi_name() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script("ANALYSER KPI = COMPTER() DEPUIS circulation;")
    assert "identifiant" in exc_info.value.message.lower()


def test_error_missing_closing_paren() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script("ANALYSER KPI m = MOYENNE(retard_minutes DEPUIS circulation;")
    assert ")" in exc_info.value.message


def test_error_missing_comma_between_kpis() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script(
            "ANALYSER KPI a = COMPTER() KPI b = MAX(retard_minutes) DEPUIS circulation;"
        )
    assert "virgule" in exc_info.value.message.lower()


def test_error_missing_required_function_argument() -> None:
    with pytest.raises(RailKPISyntaxError):
        parse_script("ANALYSER KPI m = MOYENNE() DEPUIS circulation;")
    with pytest.raises(RailKPISyntaxError):
        parse_script("ANALYSER KPI t = TAUX() DEPUIS circulation;")
    with pytest.raises(RailKPISyntaxError):
        parse_script("ANALYSER KPI r = RAPPORT(a) DEPUIS circulation;")


def test_error_compter_rejects_arguments() -> None:
    with pytest.raises(RailKPISyntaxError):
        parse_script("ANALYSER KPI nb = COMPTER(id) DEPUIS circulation;")


def test_error_incomplete_operator() -> None:
    with pytest.raises(RailKPISyntaxError):
        parse_script(
            "ANALYSER KPI nb = COMPTER() DEPUIS circulation FILTRER retard_minutes >;"
        )


def test_error_invalid_order_direction() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script(
            "ANALYSER KPI nb = COMPTER() DEPUIS circulation TRIER_PAR nb HAUT;"
        )
    assert "invalide" in exc_info.value.message.lower()


def test_error_clause_out_of_order() -> None:
    with pytest.raises(RailKPISyntaxError) as exc_info:
        parse_script(
            "ANALYSER KPI nb = COMPTER() DEPUIS circulation "
            "TRIER_PAR nb DESC FILTRER retard_minutes > 5;"
        )
    assert "ordre" in exc_info.value.message.lower()


def test_error_empty_script() -> None:
    with pytest.raises(RailKPISyntaxError):
        parse_script("   ")
