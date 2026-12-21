"""Tests unitaires du générateur SQL PostgreSQL (SQLGenerator)."""

from __future__ import annotations

import pytest

from lexer.lexer import Lexer
from parser.parser import Parser
from semantic.contracts import (
    JoinInfo,
    StationFilterMapping,
    ValidatedProgram,
    ValidatedQuery,
)
from sql_generator.generator import SQLGenerationError, SQLGenerator

BASE_COLUMNS: dict[str, str] = {
    "id_circulation": "c.id_circulation",
    "date_circulation": "c.date_circulation",
    "retard_minutes": "c.retard_minutes",
    "annule": "c.annule",
    "distance_km": "c.distance_km",
}

COMPUTED_COLUMNS: dict[str, str] = {
    "mois": "EXTRACT(MONTH FROM c.date_circulation)",
}


def validate_fixture(
    script: str,
    *,
    joins: list[JoinInfo] | None = None,
    station_filters: list[StationFilterMapping] | None = None,
    computed_columns: dict[str, str] | None = None,
    allowed_columns: dict[str, str] | None = None,
) -> ValidatedProgram:
    """Construit un ValidatedProgram fictif pour tester SQLGenerator sans PostgreSQL."""
    program = Parser(Lexer(script).tokenize()).parse()
    validated_queries: list[ValidatedQuery] = []
    for query in program.queries:
        validated_queries.append(
            ValidatedQuery(
                query=query,
                source_alias="c",
                allowed_columns=dict(BASE_COLUMNS if allowed_columns is None else allowed_columns),
                computed_columns=dict(COMPUTED_COLUMNS if computed_columns is None else computed_columns),
                joins=list(joins or []),
                station_filters=list(station_filters or []),
                allowed_kpi_names={k.name for k in query.kpis},
                is_validated=True,
                validation_source="pytest_fixture",
            )
        )
    return ValidatedProgram(queries=validated_queries, is_validated=True)


@pytest.fixture
def depart_join() -> JoinInfo:
    return JoinInfo(
        table="gare",
        alias="gd",
        left_table="c",
        left_column="id_gare_depart",
        right_table="gd",
        right_column="id_gare",
    )


@pytest.fixture
def arrivee_join() -> JoinInfo:
    return JoinInfo(
        table="gare",
        alias="ga",
        left_table="c",
        left_column="id_gare_arrivee",
        right_table="ga",
        right_column="id_gare",
    )


def test_simple_select_and_avg() -> None:
    vq = validate_fixture(
        "ANALYSER KPI retard_moyen = MOYENNE(retard_minutes) DEPUIS circulation;"
    )
    res = SQLGenerator().generate(vq)
    assert "SELECT" in res.sql
    assert "AVG(c.retard_minutes) AS retard_moyen" in res.sql
    assert "FROM circulation c" in res.sql
    assert res.params == ()


def test_multiple_aggregates_sum_count_min_max() -> None:
    script = """
    ANALYSER
        KPI total_retard = SOMME(retard_minutes),
        KPI nb_trains = COMPTER(),
        KPI retard_min = MIN(retard_minutes),
        KPI retard_max = MAX(retard_minutes)
    DEPUIS circulation;
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert "SUM(c.retard_minutes) AS total_retard" in res.sql
    assert "COUNT(*) AS nb_trains" in res.sql
    assert "MIN(c.retard_minutes) AS retard_min" in res.sql
    assert "MAX(c.retard_minutes) AS retard_max" in res.sql
    assert res.params == ()


def test_taux_with_parameterized_condition() -> None:
    script = """
    ANALYSER
        KPI taux_retard = TAUX(retard_minutes > 5)
    DEPUIS circulation;
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert (
        "100.0 * COUNT(*) FILTER (WHERE c.retard_minutes > %s) "
        "/ NULLIF(COUNT(*), 0) AS taux_retard"
    ) in res.sql
    assert res.params == (5,)


def test_rapport_safe_decimal_division() -> None:
    script = """
    ANALYSER
        KPI ratio = RAPPORT(SOMME(retard_minutes), COMPTER())
    DEPUIS circulation;
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert "1.0 * SUM(c.retard_minutes) / NULLIF(COUNT(*), 0) AS ratio" in res.sql
    assert res.params == ()


def test_reference_query_group_by_and_order_by_and_param_order() -> None:
    script = """
    ANALYSER
        KPI retard_moyen = MOYENNE(retard_minutes),
        KPI taux_retard = TAUX(retard_minutes > 5)
    DEPUIS circulation
    FILTRER date_circulation >= "2026-01-01"
    GROUPER_PAR mois
    TRIER_PAR retard_moyen DESC;
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert "EXTRACT(MONTH FROM c.date_circulation) AS mois" in res.sql
    assert "AVG(c.retard_minutes) AS retard_moyen" in res.sql
    assert "WHERE c.date_circulation >= %s" in res.sql
    assert "GROUP BY EXTRACT(MONTH FROM c.date_circulation)" in res.sql
    assert "ORDER BY retard_moyen DESC" in res.sql
    # Le paramètre de TAUX (5) apparaît avant celui de WHERE ("2026-01-01").
    assert res.params == (5, "2026-01-01")
    assert res.sql.count("%s") == len(res.params)


def test_join_for_depart_station(depart_join: JoinInfo) -> None:
    script = """
    ANALYSER KPI retard_moyen = MOYENNE(retard_minutes)
    DEPUIS circulation
    VIA DEPART("Rabat");
    """
    vq = validate_fixture(script, joins=[depart_join])
    res = SQLGenerator().generate(vq)
    assert "JOIN gare gd ON gd.id_gare = c.id_gare_depart" in res.sql
    assert "WHERE gd.nom_gare = %s" in res.sql
    assert res.params == ("Rabat",)


def test_join_for_arrivee_station(arrivee_join: JoinInfo) -> None:
    script = """
    ANALYSER KPI total_trains = COMPTER()
    DEPUIS circulation
    VIA ARRIVEE("Casa Voyageurs");
    """
    vq = validate_fixture(script, joins=[arrivee_join])
    res = SQLGenerator().generate(vq)
    assert "JOIN gare ga ON ga.id_gare = c.id_gare_arrivee" in res.sql
    assert "WHERE ga.nom_gare = %s" in res.sql
    assert res.params == ("Casa Voyageurs",)


def test_multiple_joins_and_single_where_clause(
    depart_join: JoinInfo, arrivee_join: JoinInfo
) -> None:
    script = """
    ANALYSER
        KPI total_trains = COMPTER(),
        KPI retard_max = MAX(retard_minutes)
    DEPUIS circulation
    VIA DEPART("Rabat") ET ARRIVEE("Casa Voyageurs")
    FILTRER annule = FAUX
    TRIER_PAR retard_max DESC;
    """
    vq = validate_fixture(script, joins=[depart_join, arrivee_join])
    res = SQLGenerator().generate(vq)
    assert res.sql.count("WHERE ") == 1
    assert "JOIN gare gd ON gd.id_gare = c.id_gare_depart" in res.sql
    assert "JOIN gare ga ON ga.id_gare = c.id_gare_arrivee" in res.sql
    assert "gd.nom_gare = %s" in res.sql
    assert "ga.nom_gare = %s" in res.sql
    assert "c.annule = %s" in res.sql
    assert res.params == ("Rabat", "Casa Voyageurs", False)


def test_missing_join_for_via_raises_error() -> None:
    script = """
    ANALYSER KPI nb = COMPTER()
    DEPUIS circulation
    VIA DEPART("Rabat");
    """
    vq = validate_fixture(script, joins=[])
    with pytest.raises(SQLGenerationError) as exc_info:
        SQLGenerator().generate(vq)
    assert "jointure" in str(exc_info.value).lower()


def test_sql_injection_value_is_parameterized(depart_join: JoinInfo) -> None:
    evil_station = "Rabat' OR '1'='1; DROP TABLE circulation; --"
    script = (
        f'ANALYSER KPI nb = COMPTER() DEPUIS circulation '
        f'VIA DEPART("{evil_station}");'
    )
    vq = validate_fixture(script, joins=[depart_join])
    res = SQLGenerator().generate(vq)
    assert "DROP TABLE" not in res.sql
    assert "OR '1'='1" not in res.sql
    assert "WHERE gd.nom_gare = %s" in res.sql
    assert res.params == (evil_station,)


def test_nested_boolean_expressions_and_precedence() -> None:
    script = """
    ANALYSER KPI nb = COMPTER()
    DEPUIS circulation
    FILTRER retard_minutes > 5 ET (annule = VRAI OU retard_minutes > 30);
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert (
        "WHERE c.retard_minutes > %s AND (c.annule = %s OR c.retard_minutes > %s)"
        in res.sql
    )
    assert res.params == (5, True, 30)


def test_via_combined_with_or_filter_is_parenthesized(depart_join: JoinInfo) -> None:
    script = """
    ANALYSER KPI nb = COMPTER()
    DEPUIS circulation
    VIA DEPART("Rabat")
    FILTRER retard_minutes > 5 OU annule = VRAI;
    """
    res = SQLGenerator().generate(validate_fixture(script, joins=[depart_join]))
    assert (
        "WHERE gd.nom_gare = %s\n  AND (c.retard_minutes > %s OR c.annule = %s)"
        in res.sql
    )
    assert res.params == ("Rabat", 5, True)


def test_null_comparison_generates_is_null() -> None:
    script = """
    ANALYSER KPI nb = COMPTER()
    DEPUIS circulation
    FILTRER retard_minutes <> NULL;
    """
    res = SQLGenerator().generate(validate_fixture(script))
    assert "WHERE c.retard_minutes IS NOT NULL" in res.sql
    assert res.params == ()


def test_unvalidated_column_is_rejected() -> None:
    script = "ANALYSER KPI m = MOYENNE(colonne_inconnue) DEPUIS circulation;"
    with pytest.raises(SQLGenerationError):
        SQLGenerator().generate(validate_fixture(script))


def test_unvalidated_ast_flag_is_rejected() -> None:
    program = Parser(
        Lexer("ANALYSER KPI nb = COMPTER() DEPUIS circulation;").tokenize()
    ).parse()
    unvalidated = ValidatedProgram(
        queries=[
            ValidatedQuery(
                query=program.queries[0],
                source_alias="c",
                is_validated=False,
            )
        ],
        is_validated=False,
    )
    with pytest.raises(SQLGenerationError):
        SQLGenerator().generate(unvalidated)


def test_generate_all_multiple_queries() -> None:
    script = """
    ANALYSER KPI a = COMPTER() DEPUIS circulation FILTRER retard_minutes > 5;
    ANALYSER KPI b = MAX(retard_minutes) DEPUIS circulation FILTRER annule = FAUX;
    """
    results = SQLGenerator().generate_all(validate_fixture(script))
    assert len(results) == 2
    assert results[0].params == (5,)
    assert results[1].params == (False,)
