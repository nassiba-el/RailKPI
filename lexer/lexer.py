"""Analyseur lexical (lexer) du langage RailKPI.

Transforme un script texte RailKPI en une liste ordonnée de tokens avec
suivi précis des lignes et colonnes, gestion des commentaires simples et
multilignes, et détection explicite des erreurs lexicales.
"""

from __future__ import annotations

from .tokens import (
    FUNCTIONS,
    KEYWORDS,
    MULTI_CHAR_OPERATORS,
    PUNCTUATION_CHARS,
    SINGLE_CHAR_OPERATORS,
    Token,
    TokenType,
)


class LexicalError(Exception):
    """Exception levée lorsqu'une erreur lexicale est détectée dans le script."""

    def __init__(self, message: str, line: int, column: int) -> None:
        self.message = message
        self.line = line
        self.column = column
        super().__init__(
            f"Erreur lexicale ligne {line}, colonne {column} : {message}"
        )


class Lexer:
    """Analyseur lexical parcourant le script RailKPI caractère par caractère."""

    def __init__(self, source: str) -> None:
        if not isinstance(source, str):
            raise TypeError("Le script source doit être une chaîne de caractères.")
        self.source = source
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.column = 1

    def _current(self) -> str | None:
        """Retourne le caractère courant sans avancer, ou None en fin de texte."""
        if self.pos >= self.length:
            return None
        return self.source[self.pos]

    def _peek(self, offset: int = 1) -> str | None:
        """Retourne le caractère situé à pos + offset sans avancer."""
        index = self.pos + offset
        if index >= self.length:
            return None
        return self.source[index]

    def _advance(self) -> str:
        """Consomme le caractère courant et met à jour la position (ligne, colonne)."""
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\r":
            # Gère les fins de ligne Windows (\r\n) comme un seul saut de ligne.
            if self.pos < self.length and self.source[self.pos] == "\n":
                self.pos += 1
            self.line += 1
            self.column = 1
            return "\n"
        if ch == "\n":
            self.line += 1
            self.column = 1
            return ch
        self.column += 1
        return ch

    def _skip_whitespace(self) -> None:
        """Ignore les espaces, tabulations et retours à la ligne."""
        while (ch := self._current()) is not None and ch.isspace():
            self._advance()

    def _skip_single_line_comment(self) -> None:
        """Ignore un commentaire simple commençant par '--' jusqu'à la fin de ligne."""
        # Consomme '--'
        self._advance()
        self._advance()
        while (ch := self._current()) is not None and ch not in ("\n", "\r"):
            self._advance()

    def _skip_multi_line_comment(self) -> None:
        """Ignore un commentaire multiligne '/* ... */' en maintenant ligne/colonne."""
        start_line, start_col = self.line, self.column
        # Consomme '/*'
        self._advance()
        self._advance()
        while self._current() is not None:
            if self._current() == "*" and self._peek() == "/":
                self._advance()
                self._advance()
                return
            self._advance()
        raise LexicalError(
            "Commentaire multiligne non fermé ('*/' attendu).",
            start_line,
            start_col,
        )

    def _read_string(self) -> Token:
        """Lit une chaîne de caractères délimitée par des guillemets doubles."""
        start_line, start_col = self.line, self.column
        # Consomme le guillemet ouvrant '"'
        self._advance()
        chars: list[str] = []

        while (ch := self._current()) is not None:
            if ch == '"':
                self._advance()
                return Token(TokenType.CHAINE, "".join(chars), start_line, start_col)

            if ch in ("\n", "\r"):
                raise LexicalError(
                    "Chaîne de caractères non terminée avant la fin de ligne.",
                    start_line,
                    start_col,
                )

            if ch == "\\":
                self._advance()
                escaped = self._current()
                if escaped is None:
                    raise LexicalError(
                        "Chaîne de caractères non terminée après un caractère d'échappement.",
                        start_line,
                        start_col,
                    )
                escape_map = {'"': '"', "\\": "\\", "n": "\n", "t": "\t"}
                if escaped in escape_map:
                    chars.append(escape_map[escaped])
                else:
                    chars.append("\\")
                    chars.append(escaped)
                self._advance()
                continue

            chars.append(self._advance())

        raise LexicalError(
            "Chaîne de caractères non terminée (guillemet fermant '\"' attendu).",
            start_line,
            start_col,
        )

    def _read_number(self) -> Token:
        """Lit un nombre entier ou décimal et rejette les formats invalides."""
        start_line, start_col = self.line, self.column
        chars: list[str] = []

        while (ch := self._current()) is not None and ch.isdigit():
            chars.append(self._advance())

        if self._current() == ".":
            chars.append(self._advance())
            if self._current() is None or not self._current().isdigit():
                raise LexicalError(
                    f"Format numérique invalide : '{''.join(chars)}' (chiffres attendus après le point).",
                    start_line,
                    start_col,
                )
            while (ch := self._current()) is not None and ch.isdigit():
                chars.append(self._advance())

            if self._current() == ".":
                chars.append(self._advance())
                raise LexicalError(
                    f"Format numérique invalide : '{''.join(chars)}' (plusieurs points décimaux).",
                    start_line,
                    start_col,
                )

        # Rejette les séquences comme "12abc" ou "3.5x" collées sans séparateur.
        if (next_ch := self._current()) is not None and (
            next_ch.isalpha() or next_ch == "_"
        ):
            bad_suffix = []
            while (ch := self._current()) is not None and (
                ch.isalnum() or ch == "_"
            ):
                bad_suffix.append(self._advance())
            invalid = "".join(chars) + "".join(bad_suffix)
            raise LexicalError(
                f"Format numérique invalide : '{invalid}'.",
                start_line,
                start_col,
            )

        return Token(TokenType.NOMBRE, "".join(chars), start_line, start_col)

    def _read_identifier_or_keyword(self) -> Token:
        """Lit un identifiant, un mot-clé réservé ou un nom de fonction."""
        start_line, start_col = self.line, self.column
        chars: list[str] = []

        while (ch := self._current()) is not None and (ch.isalnum() or ch == "_"):
            chars.append(self._advance())

        lexeme = "".join(chars)
        upper = lexeme.upper()

        if upper in KEYWORDS:
            return Token(TokenType.KEYWORD, upper, start_line, start_col)
        if upper in FUNCTIONS:
            return Token(TokenType.FUNCTION, upper, start_line, start_col)
        return Token(TokenType.ID, lexeme, start_line, start_col)

    def _read_multi_char_operator(self) -> Token | None:
        """Tente de lire un opérateur à plusieurs caractères avant ceux à un caractère."""
        for op in MULTI_CHAR_OPERATORS:
            if self.source.startswith(op, self.pos):
                start_line, start_col = self.line, self.column
                for _ in op:
                    self._advance()
                return Token(TokenType.OPERATOR, op, start_line, start_col)
        return None

    def tokenize(self) -> list[Token]:
        """Analyse le script complet et retourne la liste des tokens terminée par EOF."""
        tokens: list[Token] = []

        while self._current() is not None:
            ch = self._current()
            assert ch is not None

            if ch.isspace():
                self._skip_whitespace()
                continue

            if ch == "-" and self._peek() == "-":
                self._skip_single_line_comment()
                continue

            if ch == "/" and self._peek() == "*":
                self._skip_multi_line_comment()
                continue

            if ch == '"':
                tokens.append(self._read_string())
                continue

            if ch.isdigit():
                tokens.append(self._read_number())
                continue

            if ch.isalpha() or ch == "_":
                tokens.append(self._read_identifier_or_keyword())
                continue

            multi_op = self._read_multi_char_operator()
            if multi_op is not None:
                tokens.append(multi_op)
                continue

            if ch in SINGLE_CHAR_OPERATORS:
                start_line, start_col = self.line, self.column
                self._advance()
                tokens.append(Token(TokenType.OPERATOR, ch, start_line, start_col))
                continue

            if ch in PUNCTUATION_CHARS:
                start_line, start_col = self.line, self.column
                self._advance()
                tokens.append(
                    Token(TokenType.PUNCTUATION, ch, start_line, start_col)
                )
                continue

            raise LexicalError(
                f"Caractère inconnu : {ch!r}.",
                self.line,
                self.column,
            )

        tokens.append(Token(TokenType.EOF, "", self.line, self.column))
        return tokens
