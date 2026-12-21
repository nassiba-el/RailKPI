"""Démonstration locale en ligne de commande du module Membre 2 (RailKPI).

Permet de tester :
1. L'analyse lexicale (tokens).
2. L'analyse syntaxique et la construction de l'AST.
3. Les erreurs lexicales et syntaxiques avec ligne et colonne.
4. La génération SQL PostgreSQL via un adaptateur de démonstration clairement
   distinct du véritable module sémantique (membre 3).

Usage :
    python main.py
    python main.py examples/exemple1.rk
    python main.py --all-examples
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lexer.lexer import Lexer, LexicalError
from parser.ast_nodes import Program, format_ast
from parser.parser import Parser, RailKPISyntaxError
from semantic.contracts import (
    JoinInfo,
    StationFilterMapping,
    ValidatedProgram,
    ValidatedQuery,
)
from sql_generator.generator import SQLGenerationError, SQLGenerator

# ---------------------------------------------------------------------------
# Adaptateur de DÉMONSTRATION (ne remplace PAS le module sémantique membre 3)
# ---------------------------------------------------------------------------

_DEMO_ALLOWED_COLUMNS: dict[str, str] = {
    "id_circulation": "c.id_circulation",
    "id_train": "c.id_train",
    "id_ligne": "c.id_ligne",
    "id_gare_depart": "c.id_gare_depart",
    "id_gare_arrivee": "c.id_gare_arrivee",
    "date_circulation": "c.date_circulation",
    "retard_minutes": "c.retard_minutes",
    "annule": "c.annule",
    "distance_km": "c.distance_km",
}

_DEMO_COMPUTED_COLUMNS: dict[str, str] = {
    "mois": "EXTRACT(MONTH FROM c.date_circulation)",
    "annee": "EXTRACT(YEAR FROM c.date_circulation)",
}


def build_demo_validated_program(program: Program) -> ValidatedProgram:
    """Construit un ``ValidatedProgram`` FICTIF pour tester SQLGenerator sans membre 3.

    ATTENTION : cette fonction est uniquement un adaptateur de démonstration
    locale sur un schéma ferroviaire fictif. Elle ne remplace pas la véritable
    validation sémantique (existence des tables/colonnes, types, unicité KPI,
    ambiguïtés de chemins de jointure) développée par le membre 3.
    """
    validated_queries: list[ValidatedQuery] = []

    for query in program.queries:
        if query.source != "circulation":
            raise SQLGenerationError(
                f"Adaptateur de démonstration : table '{query.source}' non "
                "configurée (seule la table fictive 'circulation' est mappée)."
            )

        joins: list[JoinInfo] = []
        station_mappings: list[StationFilterMapping] = []
        seen_roles: set[str] = set()

        for sf in query.via:
            if sf.role in seen_roles:
                continue
            seen_roles.add(sf.role)
            if sf.role == "DEPART":
                joins.append(
                    JoinInfo(
                        table="gare",
                        alias="gd",
                        left_table="c",
                        left_column="id_gare_depart",
                        right_table="gd",
                        right_column="id_gare",
                    )
                )
                station_mappings.append(
                    StationFilterMapping(
                        role="DEPART",
                        table_alias="gd",
                        column="nom_gare",
                    )
                )
            elif sf.role == "ARRIVEE":
                joins.append(
                    JoinInfo(
                        table="gare",
                        alias="ga",
                        left_table="c",
                        left_column="id_gare_arrivee",
                        right_table="ga",
                        right_column="id_gare",
                    )
                )
                station_mappings.append(
                    StationFilterMapping(
                        role="ARRIVEE",
                        table_alias="ga",
                        column="nom_gare",
                    )
                )

        validated_queries.append(
            ValidatedQuery(
                query=query,
                source_alias="c",
                allowed_columns=dict(_DEMO_ALLOWED_COLUMNS),
                computed_columns=dict(_DEMO_COMPUTED_COLUMNS),
                joins=joins,
                station_filters=station_mappings,
                allowed_kpi_names={kpi.name for kpi in query.kpis},
                is_validated=True,
                validation_source="demo_adapter",
            )
        )

    return ValidatedProgram(
        queries=validated_queries,
        is_validated=True,
        validation_source="demo_adapter",
    )


def run_pipeline(script: str, title: str = "Script RailKPI") -> int:
    """Exécute Lexer -> Parser -> (Adaptateur démo) -> SQLGenerator et affiche les étapes."""
    separator = "=" * 72
    print(f"\n{separator}")
    print(f"  {title}")
    print(separator)
    print("\n[0] SCRIPT SOURCE :")
    print(script.strip())

    # Étape 1 : Lexer
    print("\n[1] ANALYSE LEXICALE (Tokens - Membre 2) :")
    try:
        tokens = Lexer(script).tokenize()
    except LexicalError as exc:
        print(f"  [ECHEC LEXICAL] {exc}")
        return 1

    for tok in tokens:
        print(f"  {tok}")

    # Étape 2 : Parser -> AST brut
    print("\n[2] ANALYSE SYNTAXIQUE (AST produit par le Parser - Membre 2) :")
    try:
        ast = Parser(tokens).parse()
    except RailKPISyntaxError as exc:
        print(f"  [ECHEC SYNTAXIQUE] {exc}")
        return 1

    print(format_ast(ast))

    # Étape 3 : Adaptateur fictif (en attendant le module sémantique du membre 3)
    print("\n[3] VALIDATION SÉMANTIQUE :")
    print(
        "  (MODE DÉMONSTRATION : aucune vraie analyse sémantique effectuée.\n"
        "   Un adaptateur fictif simule le contrat de sortie du Membre 3.)"
    )
    try:
        validated_ast = build_demo_validated_program(ast)
    except SQLGenerationError as exc:
        print(f"  [NON MAPPÉ EN DÉMO] {exc}")
        return 1

    # Étape 4 : Génération SQL PostgreSQL
    print("\n[4] GÉNÉRATION SQL POSTGRESQL (Membre 2) :")
    try:
        sql_result = SQLGenerator().generate(validated_ast)
    except SQLGenerationError as exc:
        print(f"  [ECHEC GÉNÉRATION SQL] {exc}")
        return 1

    print(sql_result.sql)
    print(f"\n  Paramètres (psycopg2) : {sql_result.params!r}")
    return 0


def read_interactive_script() -> str:
    """Permet à l'utilisateur de saisir un script RailKPI depuis le terminal."""
    print(
        "Saisissez votre script RailKPI (terminez par une ligne contenant uniquement 'FIN') :"
    )
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip().upper() == "FIN":
            break
        lines.append(line)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée de la démonstration locale RailKPI."""
    parser = argparse.ArgumentParser(
        description="Démonstration du module Membre 2 (Lexer, Parser, AST, SQL) de RailKPI."
    )
    parser.add_argument(
        "script_path",
        nargs="?",
        help="Chemin vers un fichier .rk à analyser.",
    )
    parser.add_argument(
        "--all-examples",
        action="store_true",
        help="Exécute tous les exemples présents dans examples/.",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Permet de saisir une requête manuellement dans le terminal.",
    )
    args = parser.parse_args(argv)

    base_dir = Path(__file__).resolve().parent

    if args.interactive:
        script = read_interactive_script()
        return run_pipeline(script, title="Saisie interactive")

    if args.all_examples:
        examples_dir = base_dir / "examples"
        exit_code = 0
        for rk_file in sorted(examples_dir.glob("*.rk")):
            content = rk_file.read_text(encoding="utf-8")
            result = run_pipeline(content, title=f"Exemple : {rk_file.name}")
            if result != 0 and "invalide" not in rk_file.name:
                exit_code = 1
        return exit_code

    if args.script_path:
        path = Path(args.script_path)
        if not path.is_file():
            print(f"Fichier introuvable : {path}", file=sys.stderr)
            return 1
        return run_pipeline(path.read_text(encoding="utf-8"), title=f"Fichier : {path}")

    # Comportement par défaut : exécute l'exemple de référence (exemple1.rk).
    default_example = base_dir / "examples" / "exemple1.rk"
    if default_example.is_file():
        return run_pipeline(
            default_example.read_text(encoding="utf-8"),
            title="Exemple de référence : examples/exemple1.rk",
        )

    print("Aucun fichier d'exemple trouvé.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
