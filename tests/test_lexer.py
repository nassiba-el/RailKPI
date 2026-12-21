"""Tests unitaires de l'analyseur lexical (Lexer) RailKPI."""

from __future__ import annotations

import pytest

from lexer.lexer import Lexer, LexicalError
from lexer.tokens import TokenType


def test_keywords_case_insensitive() -> None:
    script = (
        "analyser kpi depuis via filtrer grouper_par trier_par "
        "et ou non asc desc vrai faux null depart arrivee"
    )
    tokens = Lexer(script).tokenize()
    assert tokens[-1].type == TokenType.EOF
    content_tokens = tokens[:-1]
    assert all(tok.type == TokenType.KEYWORD for tok in content_tokens)
    assert [tok.value for tok in content_tokens] == [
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
    ]


def test_functions_case_insensitive() -> None:
    script = "moyenne Somme COMPTER min Max taux Rapport"
    tokens = Lexer(script).tokenize()[:-1]
    assert all(tok.type == TokenType.FUNCTION for tok in tokens)
    assert [tok.value for tok in tokens] == [
        "MOYENNE",
        "SOMME",
        "COMPTER",
        "MIN",
        "MAX",
        "TAUX",
        "RAPPORT",
    ]


def test_identifiers_preserve_case() -> None:
    script = "retard_minutes MaTable KPI_2026"
    tokens = Lexer(script).tokenize()[:-1]
    assert all(tok.type == TokenType.ID for tok in tokens)
    assert [tok.value for tok in tokens] == [
        "retard_minutes",
        "MaTable",
        "KPI_2026",
    ]


def test_integer_and_decimal_numbers() -> None:
    tokens = Lexer("0 10 42 3.14 100.05").tokenize()[:-1]
    assert all(tok.type == TokenType.NOMBRE for tok in tokens)
    assert [tok.value for tok in tokens] == ["0", "10", "42", "3.14", "100.05"]


def test_strings_and_escapes() -> None:
    tokens = Lexer('"Rabat" "Casa Voyageurs" "Ligne \\"A\\""').tokenize()[:-1]
    assert all(tok.type == TokenType.CHAINE for tok in tokens)
    assert [tok.value for tok in tokens] == [
        "Rabat",
        "Casa Voyageurs",
        'Ligne "A"',
    ]


def test_single_and_multi_char_operators() -> None:
    script = "= <> < > <= >= + - * /"
    tokens = Lexer(script).tokenize()[:-1]
    assert all(tok.type == TokenType.OPERATOR for tok in tokens)
    assert [tok.value for tok in tokens] == [
        "=",
        "<>",
        "<",
        ">",
        "<=",
        ">=",
        "+",
        "-",
        "*",
        "/",
    ]


def test_multi_char_operators_priority_without_spaces() -> None:
    tokens = Lexer("a<=10 b>=20 c<>30").tokenize()[:-1]
    operators = [tok.value for tok in tokens if tok.type == TokenType.OPERATOR]
    assert operators == ["<=", ">=", "<>"]


def test_punctuation() -> None:
    tokens = Lexer("(),;").tokenize()[:-1]
    assert all(tok.type == TokenType.PUNCTUATION for tok in tokens)
    assert [tok.value for tok in tokens] == ["(", ")", ",", ";"]


def test_single_line_comments_ignored_and_positions_kept() -> None:
    script = "-- commentaire de tête\nANALYSER -- inline\n    KPI total = 1"
    tokens = Lexer(script).tokenize()
    assert tokens[0].type == TokenType.KEYWORD
    assert tokens[0].value == "ANALYSER"
    assert (tokens[0].line, tokens[0].column) == (2, 1)

    assert tokens[1].type == TokenType.KEYWORD
    assert tokens[1].value == "KPI"
    assert (tokens[1].line, tokens[1].column) == (3, 5)


def test_multi_line_comments_ignored_and_positions_kept() -> None:
    script = "/* ligne 1\n   ligne 2\n*/ ANALYSER\nKPI x = 1"
    tokens = Lexer(script).tokenize()
    assert tokens[0].value == "ANALYSER"
    assert (tokens[0].line, tokens[0].column) == (3, 4)
    assert tokens[1].value == "KPI"
    assert (tokens[1].line, tokens[1].column) == (4, 1)


def test_line_and_column_tracking() -> None:
    script = 'VIA DEPART("Rabat")'
    tokens = Lexer(script).tokenize()
    assert [(t.type, t.value, t.line, t.column) for t in tokens] == [
        (TokenType.KEYWORD, "VIA", 1, 1),
        (TokenType.KEYWORD, "DEPART", 1, 5),
        (TokenType.PUNCTUATION, "(", 1, 11),
        (TokenType.CHAINE, "Rabat", 1, 12),
        (TokenType.PUNCTUATION, ")", 1, 19),
        (TokenType.EOF, "", 1, 20),
    ]


def test_eof_token_always_present() -> None:
    assert Lexer("").tokenize()[-1].type == TokenType.EOF
    assert Lexer("   \n\t  ").tokenize()[-1].type == TokenType.EOF


def test_unknown_character_raises_lexical_error() -> None:
    with pytest.raises(LexicalError) as exc_info:
        Lexer("ANALYSER @ KPI retard = 10 DEPUIS circulation").tokenize()
    err = exc_info.value
    assert err.line == 1
    assert err.column == 10
    assert "@" in err.message


def test_unterminated_string_raises_lexical_error() -> None:
    with pytest.raises(LexicalError) as exc_info:
        Lexer('VIA DEPART("Rabat)').tokenize()
    err = exc_info.value
    assert err.line == 1
    assert err.column == 12
    assert "non terminée" in err.message.lower()


def test_unterminated_multiline_comment_raises_lexical_error() -> None:
    with pytest.raises(LexicalError) as exc_info:
        Lexer("ANALYSER /* commentaire sans fin").tokenize()
    assert exc_info.value.line == 1
    assert exc_info.value.column == 10


@pytest.mark.parametrize("bad_number", ["12.", "12.34.56", "12abc"])
def test_invalid_number_formats_raise_lexical_error(bad_number: str) -> None:
    with pytest.raises(LexicalError):
        Lexer(bad_number).tokenize()


def test_crlf_line_endings_tracked_properly() -> None:
    tokens = Lexer("ANALYSER\r\nKPI x = 1").tokenize()
    assert (tokens[1].line, tokens[1].column) == (2, 1)


def test_reference_example_tokenizes_cleanly() -> None:
    script = """
    ANALYSER
        KPI retard_moyen = MOYENNE(retard_minutes),
        KPI taux_retard = TAUX(retard_minutes > 5)
    DEPUIS circulation
    FILTRER date_circulation >= "2026-01-01"
    GROUPER_PAR mois
    TRIER_PAR retard_moyen DESC;
    """
    tokens = Lexer(script).tokenize()
    assert tokens[-1].type == TokenType.EOF
    assert any(t.type == TokenType.FUNCTION and t.value == "MOYENNE" for t in tokens)
    assert any(t.type == TokenType.FUNCTION and t.value == "TAUX" for t in tokens)
    assert any(t.type == TokenType.OPERATOR and t.value == ">=" for t in tokens)
