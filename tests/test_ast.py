"""Tests unitaires des structures AST et de leur affichage."""

from __future__ import annotations

from lexer.lexer import Lexer
from parser.ast_nodes import (
    KPI,
    BinaryOp,
    FunctionCall,
    Identifier,
    Literal,
    OrderBy,
    Program,
    Query,
    StationFilter,
    UnaryOp,
    format_ast,
)
from parser.parser import Parser


def test_ast_dataclasses_equality_and_structure() -> None:
    query = Query(
        kpis=[
            KPI(
                name="retard_moyen",
                expression=FunctionCall("MOYENNE", [Identifier("retard_minutes")]),
            )
        ],
        source="circulation",
        via=[StationFilter(role="DEPART", station="Rabat")],
        where=BinaryOp(">", Identifier("retard_minutes"), Literal(5, "INT")),
        group_by="mois",
        order_by=OrderBy(kpi_name="retard_moyen", direction="DESC"),
    )
    program = Program(queries=[query])
    assert program.queries[0].source == "circulation"
    assert program.queries[0].via[0].role == "DEPART"
    assert program.queries[0].via[0].station == "Rabat"
    assert program.queries[0].order_by == OrderBy("retard_moyen", "DESC")


def test_ast_format_contains_key_elements() -> None:
    script = """
    ANALYSER
        KPI retard_moyen = MOYENNE(retard_minutes),
        KPI taux_retard = TAUX(retard_minutes > 5)
    DEPUIS circulation
    FILTRER NON annule = VRAI
    GROUPER_PAR mois
    TRIER_PAR retard_moyen DESC;
    """
    ast = Parser(Lexer(script).tokenize()).parse()
    rendered = ast.pretty()

    assert "Program(" in rendered
    assert "Query(source='circulation')" in rendered
    assert "KPI(name='retard_moyen')" in rendered
    assert "KPI(name='taux_retard')" in rendered
    assert "FunctionCall(name='MOYENNE')" in rendered
    assert "FunctionCall(name='TAUX')" in rendered
    assert "UnaryOp(op='NON')" in rendered
    assert "group_by: 'mois'" in rendered
    assert "OrderBy(kpi_name='retard_moyen', direction='DESC')" in rendered


def test_format_ast_on_standalone_nodes() -> None:
    node = UnaryOp("NON", Literal(False, "BOOL"))
    output = format_ast(node)
    assert "UnaryOp(op='NON')" in output
    assert "Literal(value=False, type='BOOL')" in output
