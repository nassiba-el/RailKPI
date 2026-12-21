"""Analyseur syntaxique (parser) descendant récursif pour le langage RailKPI.

Construit un AST à partir de la liste de tokens produite par le Lexer, en
respectant strictement la grammaire EBNF et la priorité des opérateurs.
Aucune validation sémantique n'est effectuée ici (responsabilité du membre 3).
"""

from __future__ import annotations

from lexer.tokens import Token, TokenType

from .ast_nodes import (
    KPI,
    BinaryOp,
    Expression,
    FunctionCall,
    Identifier,
    Literal,
    OrderBy,
    Program,
    Query,
    StationFilter,
    UnaryOp,
)

COMPARISON_OPERATORS: frozenset[str] = frozenset({"=", "<>", "<", ">", "<=", ">="})
ADDITIVE_OPERATORS: frozenset[str] = frozenset({"+", "-"})
MULTIPLICATIVE_OPERATORS: frozenset[str] = frozenset({"*", "/"})
SINGLE_IDENTIFIER_FUNCTIONS: frozenset[str] = frozenset(
    {"MOYENNE", "SOMME", "MIN", "MAX"}
)
CLAUSE_KEYWORDS: frozenset[str] = frozenset(
    {"VIA", "FILTRER", "GROUPER_PAR", "TRIER_PAR"}
)


class RailKPISyntaxError(Exception):
    """Exception levée lorsqu'une erreur syntaxique est détectée."""

    def __init__(self, message: str, line: int, column: int) -> None:
        self.message = message
        self.line = line
        self.column = column
        super().__init__(
            f"Erreur syntaxique ligne {line}, colonne {column} :\n{message}"
        )


class Parser:
    """Parser descendant récursif transformant des tokens en un AST Program."""

    def __init__(self, tokens: list[Token]) -> None:
        if not tokens:
            raise RailKPISyntaxError(
                "Liste de tokens vide (token EOF attendu).",
                line=1,
                column=1,
            )
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------------
    # Utilitaires de navigation dans les tokens
    # ------------------------------------------------------------------

    def _current(self) -> Token:
        """Retourne le token courant (ou le dernier token EOF)."""
        if self.pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.pos]

    def _is_at_end(self) -> bool:
        """Indique si le parseur a atteint le token EOF."""
        return self._current().type == TokenType.EOF

    def _advance(self) -> Token:
        """Consomme et retourne le token courant."""
        token = self._current()
        if not self._is_at_end():
            self.pos += 1
        return token

    def _check(self, token_type: TokenType, value: str | None = None) -> bool:
        """Vérifie sans consommer si le token courant correspond au type/valeur."""
        token = self._current()
        if token.type != token_type:
            return False
        if value is not None and token.value != value:
            return False
        return True

    def _match(self, token_type: TokenType, value: str | None = None) -> bool:
        """Consomme le token courant s'il correspond et retourne True, sinon False."""
        if self._check(token_type, value):
            self._advance()
            return True
        return False

    def _expect(
        self,
        token_type: TokenType,
        value: str | None = None,
        error_message: str | None = None,
    ) -> Token:
        """Consomme le token attendu ou lève une RailKPISyntaxError explicite."""
        token = self._current()
        if self._check(token_type, value):
            return self._advance()

        if error_message is None:
            expected = f"'{value}'" if value is not None else token_type.value
            found = "fin du script" if self._is_at_end() else f"'{token.value}'"
            error_message = f"{expected} attendu, mais {found} trouvé."

        raise RailKPISyntaxError(error_message, token.line, token.column)

    # ------------------------------------------------------------------
    # Point d'entrée et structure générale du programme
    # ------------------------------------------------------------------

    def parse(self) -> Program:
        """Analyse le flux de tokens et retourne l'AST complet du programme."""
        return self.parse_program()

    def parse_program(self) -> Program:
        """PROGRAMME ::= REQUETE (';' REQUETE)* ';'? EOF"""
        if self._is_at_end():
            token = self._current()
            raise RailKPISyntaxError(
                "Le script est vide : au moins une requête ANALYSER est attendue.",
                token.line,
                token.column,
            )

        queries: list[Query] = [self.parse_query()]

        while self._match(TokenType.PUNCTUATION, ";"):
            if self._is_at_end():
                break
            queries.append(self.parse_query())

        if not self._is_at_end():
            token = self._current()
            if token.type == TokenType.KEYWORD and token.value in CLAUSE_KEYWORDS:
                raise RailKPISyntaxError(
                    f"Clause '{token.value}' placée dans un ordre non autorisé. "
                    "Ordre attendu : ANALYSER ... DEPUIS ... [VIA] [FILTRER] "
                    "[GROUPER_PAR] [TRIER_PAR].",
                    token.line,
                    token.column,
                )
            raise RailKPISyntaxError(
                f"Token inattendu '{token.value}'. "
                "Un point-virgule ';' ou la fin du script était attendu.",
                token.line,
                token.column,
            )

        return Program(queries=queries)

    def parse_query(self) -> Query:
        """REQUETE ::= 'ANALYSER' LISTE_KPI 'DEPUIS' ID VIA? FILTRE? GROUP? ORDER?"""
        self._expect(
            TokenType.KEYWORD,
            "ANALYSER",
            "Une requête doit commencer par le mot-clé 'ANALYSER'.",
        )

        kpis = self.parse_kpi_list()

        self._expect(
            TokenType.KEYWORD,
            "DEPUIS",
            "La clause obligatoire 'DEPUIS <nom_table>' est absente.",
        )

        source_token = self._expect(
            TokenType.ID,
            error_message="Un nom de table est attendu après 'DEPUIS'.",
        )

        via: list[StationFilter] = []
        if self._check(TokenType.KEYWORD, "VIA"):
            via = self.parse_via_clause()

        where: Expression | None = None
        if self._check(TokenType.KEYWORD, "FILTRER"):
            where = self.parse_filter_clause()

        group_by: str | None = None
        if self._check(TokenType.KEYWORD, "GROUPER_PAR"):
            group_by = self.parse_group_clause()

        order_by: OrderBy | None = None
        if self._check(TokenType.KEYWORD, "TRIER_PAR"):
            order_by = self.parse_order_clause()

        return Query(
            kpis=kpis,
            source=source_token.value,
            via=via,
            where=where,
            group_by=group_by,
            order_by=order_by,
        )

    # ------------------------------------------------------------------
    # Clauses de la requête
    # ------------------------------------------------------------------

    def parse_kpi_list(self) -> list[KPI]:
        """LISTE_KPI ::= KPI (',' KPI)*"""
        kpis: list[KPI] = [self.parse_kpi()]

        while True:
            if self._match(TokenType.PUNCTUATION, ","):
                kpis.append(self.parse_kpi())
            elif self._check(TokenType.KEYWORD, "KPI"):
                token = self._current()
                raise RailKPISyntaxError(
                    "Virgule ',' manquante entre deux définitions KPI.",
                    token.line,
                    token.column,
                )
            else:
                break

        return kpis

    def parse_kpi(self) -> KPI:
        """KPI ::= 'KPI' IDENTIFIANT '=' EXPRESSION"""
        self._expect(
            TokenType.KEYWORD,
            "KPI",
            "Le mot-clé 'KPI' est attendu pour définir un indicateur.",
        )

        name_token = self._expect(
            TokenType.ID,
            error_message="Un nom d'identifiant est attendu après 'KPI'.",
        )

        self._expect(
            TokenType.OPERATOR,
            "=",
            f"Le signe '=' est attendu après le nom du KPI '{name_token.value}'.",
        )

        expression = self.parse_expression()
        return KPI(name=name_token.value, expression=expression)

    def parse_via_clause(self) -> list[StationFilter]:
        """VIA_CLAUSE ::= 'VIA' CONDITION_GARE ('ET' CONDITION_GARE)*"""
        self._expect(TokenType.KEYWORD, "VIA")
        conditions: list[StationFilter] = [self.parse_station_condition()]

        while self._match(TokenType.KEYWORD, "ET"):
            conditions.append(self.parse_station_condition())

        return conditions

    def parse_station_condition(self) -> StationFilter:
        """CONDITION_GARE ::= ('DEPART' | 'ARRIVEE') '(' CHAINE ')'"""
        token = self._current()
        if not (
            token.type == TokenType.KEYWORD and token.value in ("DEPART", "ARRIVEE")
        ):
            raise RailKPISyntaxError(
                "Mot-clé 'DEPART' ou 'ARRIVEE' attendu dans la clause VIA.",
                token.line,
                token.column,
            )

        role_token = self._advance()
        self._expect(
            TokenType.PUNCTUATION,
            "(",
            f"Parenthèse ouvrante '(' attendue après '{role_token.value}'.",
        )
        station_token = self._expect(
            TokenType.CHAINE,
            error_message=(
                f"Une chaîne de caractères indiquant le nom de la gare est attendue "
                f"dans {role_token.value}(...)."
            ),
        )
        self._expect(
            TokenType.PUNCTUATION,
            ")",
            f"Parenthèse fermante ')' attendue après le nom de gare dans {role_token.value}(...).",
        )

        role = "DEPART" if role_token.value == "DEPART" else "ARRIVEE"
        return StationFilter(role=role, station=station_token.value)

    def parse_filter_clause(self) -> Expression:
        """FILTRE_CLAUSE ::= 'FILTRER' EXPRESSION"""
        self._expect(TokenType.KEYWORD, "FILTRER")
        return self.parse_expression()

    def parse_group_clause(self) -> str:
        """GROUP_CLAUSE ::= 'GROUPER_PAR' IDENTIFIANT"""
        self._expect(TokenType.KEYWORD, "GROUPER_PAR")
        col_token = self._expect(
            TokenType.ID,
            error_message="Un identifiant de regroupement est attendu après 'GROUPER_PAR'.",
        )
        return col_token.value

    def parse_order_clause(self) -> OrderBy:
        """ORDER_CLAUSE ::= 'TRIER_PAR' IDENTIFIANT ('ASC' | 'DESC')?"""
        self._expect(TokenType.KEYWORD, "TRIER_PAR")
        kpi_token = self._expect(
            TokenType.ID,
            error_message="Un nom de KPI est attendu après 'TRIER_PAR'.",
        )

        direction: str = "ASC"
        if self._match(TokenType.KEYWORD, "ASC"):
            direction = "ASC"
        elif self._match(TokenType.KEYWORD, "DESC"):
            direction = "DESC"
        elif not self._is_at_end() and not self._check(TokenType.PUNCTUATION, ";"):
            next_tok = self._current()
            if next_tok.type == TokenType.KEYWORD and next_tok.value in CLAUSE_KEYWORDS:
                raise RailKPISyntaxError(
                    f"Clause '{next_tok.value}' placée dans un ordre non autorisé après 'TRIER_PAR'.",
                    next_tok.line,
                    next_tok.column,
                )
            raise RailKPISyntaxError(
                f"Direction de tri invalide '{next_tok.value}'. "
                "Valeurs autorisées : 'ASC' ou 'DESC'.",
                next_tok.line,
                next_tok.column,
            )

        return OrderBy(
            kpi_name=kpi_token.value,
            direction="DESC" if direction == "DESC" else "ASC",
        )

    # ------------------------------------------------------------------
    # Expressions et priorités des opérateurs
    # (de la plus faible à la plus forte : OU < ET < NON < comparaison < +- < */ < primaire)
    # ------------------------------------------------------------------

    def parse_expression(self) -> Expression:
        """EXPRESSION ::= OR_EXPR"""
        return self.parse_or_expression()

    def parse_or_expression(self) -> Expression:
        """OR_EXPR ::= AND_EXPR ('OU' AND_EXPR)*"""
        expr = self.parse_and_expression()
        while self._match(TokenType.KEYWORD, "OU"):
            right = self.parse_and_expression()
            expr = BinaryOp(operator="OU", left=expr, right=right)
        return expr

    def parse_and_expression(self) -> Expression:
        """AND_EXPR ::= NOT_EXPR ('ET' NOT_EXPR)*"""
        expr = self.parse_not_expression()
        while self._match(TokenType.KEYWORD, "ET"):
            right = self.parse_not_expression()
            expr = BinaryOp(operator="ET", left=expr, right=right)
        return expr

    def parse_not_expression(self) -> Expression:
        """NOT_EXPR ::= 'NON' NOT_EXPR | COMPARAISON"""
        if self._match(TokenType.KEYWORD, "NON"):
            operand = self.parse_not_expression()
            return UnaryOp(operator="NON", operand=operand)
        return self.parse_comparison()

    def parse_comparison(self) -> Expression:
        """COMPARAISON ::= ADD_EXPR (OP_COMPARAISON ADD_EXPR)?"""
        expr = self.parse_addition()
        token = self._current()
        if token.type == TokenType.OPERATOR and token.value in COMPARISON_OPERATORS:
            op = self._advance().value
            right = self.parse_addition()
            return BinaryOp(operator=op, left=expr, right=right)
        return expr

    def parse_addition(self) -> Expression:
        """ADD_EXPR ::= MULT_EXPR (('+' | '-') MULT_EXPR)*"""
        expr = self.parse_multiplication()
        while (
            self._current().type == TokenType.OPERATOR
            and self._current().value in ADDITIVE_OPERATORS
        ):
            op = self._advance().value
            right = self.parse_multiplication()
            expr = BinaryOp(operator=op, left=expr, right=right)
        return expr

    def parse_multiplication(self) -> Expression:
        """MULT_EXPR ::= PRIMAIRE (('*' | '/') PRIMAIRE)*"""
        expr = self.parse_primary()
        while (
            self._current().type == TokenType.OPERATOR
            and self._current().value in MULTIPLICATIVE_OPERATORS
        ):
            op = self._advance().value
            right = self.parse_primary()
            expr = BinaryOp(operator=op, left=expr, right=right)
        return expr

    def parse_primary(self) -> Expression:
        """PRIMAIRE ::= FONCTION | ID | NOMBRE | CHAINE | VRAI | FAUX | NULL | '(' EXPRESSION ')'"""
        token = self._current()

        if token.type == TokenType.FUNCTION:
            return self.parse_function_call()

        if token.type == TokenType.ID:
            self._advance()
            return Identifier(name=token.value)

        if token.type == TokenType.NOMBRE:
            self._advance()
            if "." in token.value:
                return Literal(value=float(token.value), value_type="FLOAT")
            return Literal(value=int(token.value), value_type="INT")

        if token.type == TokenType.CHAINE:
            self._advance()
            return Literal(value=token.value, value_type="STRING")

        if token.type == TokenType.KEYWORD and token.value == "VRAI":
            self._advance()
            return Literal(value=True, value_type="BOOL")

        if token.type == TokenType.KEYWORD and token.value == "FAUX":
            self._advance()
            return Literal(value=False, value_type="BOOL")

        if token.type == TokenType.KEYWORD and token.value == "NULL":
            self._advance()
            return Literal(value=None, value_type="NULL")

        if self._match(TokenType.PUNCTUATION, "("):
            expr = self.parse_expression()
            self._expect(
                TokenType.PUNCTUATION,
                ")",
                "Parenthèse fermante ')' attendue après l'expression.",
            )
            return expr

        if self._is_at_end():
            raise RailKPISyntaxError(
                "Fin du script inattendue : une expression était attendue.",
                token.line,
                token.column,
            )

        raise RailKPISyntaxError(
            f"Expression invalide : token inattendu '{token.value}'.",
            token.line,
            token.column,
        )

    def parse_function_call(self) -> FunctionCall:
        """Analyse un appel de fonction RailKPI selon sa signature EBNF."""
        fn_token = self._expect(TokenType.FUNCTION)
        fn_name = fn_token.value

        self._expect(
            TokenType.PUNCTUATION,
            "(",
            f"Parenthèse ouvrante '(' attendue après la fonction '{fn_name}'.",
        )

        arguments: list[Expression] = []

        if fn_name == "COMPTER":
            if not self._check(TokenType.PUNCTUATION, ")"):
                bad = self._current()
                raise RailKPISyntaxError(
                    "La fonction 'COMPTER()' n'accepte aucun argument.",
                    bad.line,
                    bad.column,
                )
        elif fn_name in SINGLE_IDENTIFIER_FUNCTIONS:
            arg_token = self._expect(
                TokenType.ID,
                error_message=(
                    f"La fonction '{fn_name}' attend un nom de colonne (identifiant) "
                    "comme argument obligatoire."
                ),
            )
            arguments.append(Identifier(name=arg_token.value))
        elif fn_name == "TAUX":
            if self._check(TokenType.PUNCTUATION, ")"):
                cur = self._current()
                raise RailKPISyntaxError(
                    "La fonction 'TAUX' attend une condition obligatoire.",
                    cur.line,
                    cur.column,
                )
            arguments.append(self.parse_expression())
        elif fn_name == "RAPPORT":
            if self._check(TokenType.PUNCTUATION, ")"):
                cur = self._current()
                raise RailKPISyntaxError(
                    "La fonction 'RAPPORT' attend deux expressions séparées par une virgule.",
                    cur.line,
                    cur.column,
                )
            first_arg = self.parse_expression()
            self._expect(
                TokenType.PUNCTUATION,
                ",",
                "Virgule ',' attendue entre les deux arguments de la fonction 'RAPPORT'.",
            )
            second_arg = self.parse_expression()
            arguments.extend([first_arg, second_arg])
        else:
            raise RailKPISyntaxError(
                f"Fonction inconnue '{fn_name}'.",
                fn_token.line,
                fn_token.column,
            )

        self._expect(
            TokenType.PUNCTUATION,
            ")",
            f"Parenthèse fermante ')' attendue pour fermer l'appel à '{fn_name}'.",
        )

        return FunctionCall(name=fn_name, arguments=arguments)
