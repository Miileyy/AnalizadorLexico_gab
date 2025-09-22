from typing import Generator, Tuple
from .input_stream import InputStream
from .token import Token, TokenType
from .errors import LexErrorCode, LexError, HINTS
from .error_reporter import ErrorReporter

class Lexer:
    """
    Reglas:
      - Estructurales: { } [ ] , :
      - Literales entre comillas:
          ""   -> LITERAL_CADENA_VACIA
          "a"  -> LITERAL_CADENA  (debe iniciar con letra; interior libre hasta la comilla de cierre)
          números -> LITERAL_NUM si cumplen: [+-]?[0-9]+(\.[0-9]+)?((e|E)(+|-)?[0-9]+)?
      - Keywords SIN comillas (case-insensitive): TRUE / FALSE / NULL
      - Recuperación (panic mode): al error, consumir hasta ver uno de SYNC_SET y reintentar.
    """

    SYNC_SET = set(['{', '}', '[', ']', ',', ':', '"'])

    def __init__(self, stream: InputStream, reporter: ErrorReporter):
        self.s = stream
        self.reporter = reporter
        self.keywords = {
            "TRUE": TokenType.PR_TRUE,
            "FALSE": TokenType.PR_FALSE,
            "NULL": TokenType.PR_NULL,
        }

    def tokenize(self) -> Generator[Tuple[str, object], None, None]:
        while not self.s.eof():
            ch = self._peek_non_whitespace()
            if ch == "":
                break

            line, col, _ = self.s.location()

            # Símbolos estructurales de un carácter
            if ch in "{}[],:":
                self.s.advance()
                tok = self._make_struct_token(ch, line, col)
                self.reporter.inc_tokens()
                yield ("TOKEN", tok)
                continue

            # Literales entre comillas
            if ch == '"':
                yield from self._scan_quoted_literal()
                continue

            # Palabras reservadas sin comillas
            if ch.isalpha():
                yield from self._scan_keyword_or_ident()
                continue

            # Cualquier otra cosa: error + recuperación
            err = LexError(
                code=LexErrorCode.CARACTER_NO_RECONOCIDO,
                line=line, col=col, lexeme=ch,
                hint=HINTS[LexErrorCode.CARACTER_NO_RECONOCIDO]
            )
            yield ("ERROR", err)
            self._panic_recover()

        # EOF
        eof_line, eof_col, _ = self.s.location()
        eof = Token(TokenType.EOF, "", eof_line, eof_col)
        self.reporter.inc_tokens()
        yield ("TOKEN", eof)

    def _peek_non_whitespace(self) -> str:
        # Salta espacios, tabs, CR/LF y también el BOM UTF-8 si aparece
        while not self.s.eof():
            ch = self.s.peek()
            if ch == "\ufeff":  # BOM
                self.s.advance()
                continue
            if ch.isspace():    # incluye " ", \t, \r, \n y más
                self.s.advance()
                continue
            break
        return "" if self.s.eof() else self.s.peek()

    def _make_struct_token(self, ch: str, line: int, col: int) -> Token:
        mapping = {
            '{': TokenType.L_LLAVE,
            '}': TokenType.R_LLAVE,
            '[': TokenType.L_CORCHETE,
            ']': TokenType.R_CORCHETE,
            ',': TokenType.COMA,
            ':': TokenType.DOS_PUNTOS,
        }
        return Token(mapping[ch], ch, line, col)

    def _scan_quoted_literal(self):
        quote_line, quote_col, _ = self.s.location()
        self.s.advance()  # consume '"'

        if self.s.eof():
            err = LexError(
                code=LexErrorCode.CADENA_NO_CERRADA,
                line=quote_line, col=quote_col,
                lexeme='"', hint=HINTS[LexErrorCode.CADENA_NO_CERRADA]
            )
            yield ("ERROR", err)
            return

        first = self.s.peek()

        # "" -> cadena vacía
        if first == '"':
            self.s.advance()
            tok = Token(TokenType.LITERAL_CADENA_VACIA, '""', quote_line, quote_col)
            self.reporter.inc_tokens()
            yield ("TOKEN", tok)
            return

        # Si empieza con letra => string libre hasta comilla de cierre
        if first.isalpha():
            while not self.s.eof() and self.s.peek() != '"' and self.s.peek() != "\n":
                self.s.advance()

            if self.s.eof() or self.s.peek() == "\n":
                err = LexError(
                    code=LexErrorCode.CADENA_NO_CERRADA,
                    line=quote_line, col=quote_col,
                    lexeme='"...', hint=HINTS[LexErrorCode.CADENA_NO_CERRADA]
                )
                yield ("ERROR", err)
                self._panic_recover()
                return

            self.s.advance()  # consume cierre '"'
            tok = Token(TokenType.LITERAL_CADENA, "", quote_line, quote_col)
            self.reporter.inc_tokens()
            yield ("TOKEN", tok)
            return

        # Si empieza con dígito o signo => intentamos número
        if first.isdigit() or first in "+-":
            content = []
            # Consumir todos los caracteres hasta comilla de cierre o fin de línea/archivo
            while not self.s.eof() and self.s.peek() != '"' and self.s.peek() != "\n":
                content.append(self.s.advance())
            # ¿se cerró?
            if self.s.eof() or self.s.peek() == "\n":
                err = LexError(
                    code=LexErrorCode.CADENA_NO_CERRADA,
                    line=quote_line, col=quote_col,
                    lexeme='"...', hint=HINTS[LexErrorCode.CADENA_NO_CERRADA]
                )
                yield ("ERROR", err)
                self._panic_recover()
                return
            # consumir comilla de cierre
            self.s.advance()

            num = "".join(content)
            ok, err = self._validate_number(num, quote_line, quote_col)
            if ok:
                tok = Token(TokenType.LITERAL_NUM, "", quote_line, quote_col)
                self.reporter.inc_tokens()
                yield ("TOKEN", tok)
            else:
                yield ("ERROR", err)
            return

        # Otro carácter inicial -> error
        line, col, _ = self.s.location()
        bad = self.s.peek()
        hint = 'Un literal entre comillas debe iniciar con letra (cadena) o dígito/signo (número). Se encontró "' + (bad if bad != "\n" else "\\n") + '".'
        # consumir hasta sync o salto de línea (no consumimos el cierre si lo hay)
        while not self.s.eof():
            ch2 = self.s.peek()
            if ch2 in self.SYNC_SET or ch2 == "\n":
                break
            self.s.advance()
        err = LexError(
            code=LexErrorCode.CADENA_INICIA_CARACTER_INVALIDO,
            line=line, col=col, lexeme=bad, hint=hint
        )
        yield ("ERROR", err)
        return

    def _validate_number(self, s: str, line: int, col: int):
        """
        Valida s contra: [+-]?[0-9]+(\.[0-9]+)?((e|E)(+|-)?[0-9]+)?
        Retorna (True, None) si es válido; en caso contrario (False, LexError) con pista específica.
        """
        i, n = 0, len(s)

        def make_err(code: LexErrorCode, msg: str):
            return LexError(code=code, line=line, col=col, lexeme=s, hint=msg)

        if n == 0:
            return (False, make_err(LexErrorCode.NUMERO_MAL_FORMATO, "Número vacío."))

        # signo opcional
        if s[i] in "+-":
            i += 1
            if i >= n:
                return (False, make_err(LexErrorCode.NUMERO_MAL_FORMATO, "Se esperaba al menos un dígito después del signo."))

        # parte entera: al menos un dígito
        if i >= n or not s[i].isdigit():
            return (False, make_err(LexErrorCode.NUMERO_MAL_FORMATO, "Se requieren dígitos (0-9) en la parte entera."))

        while i < n and s[i].isdigit():
            i += 1

        # parte decimal opcional
        if i < n and s[i] == '.':
            i += 1
            if i >= n or not s[i].isdigit():
                return (False, make_err(LexErrorCode.NUMERO_MAL_DECIMAL, "Después del punto debe haber uno o más dígitos. Ej: 12.3, -0.7"))
            while i < n and s[i].isdigit():
                i += 1

        # exponente opcional
        if i < n and s[i] in 'eE':
            i += 1
            if i < n and s[i] in '+-':
                i += 1
            if i >= n or not s[i].isdigit():
                return (False, make_err(LexErrorCode.NUMERO_MAL_EXP, "El exponente requiere uno o más dígitos (ej: 1e9, -2.3E-4)."))
            while i < n and s[i].isdigit():
                i += 1

        # si quedaron caracteres sueltos -> formato inválido
        if i != n:
            ch = s[i]
            return (False, make_err(LexErrorCode.NUMERO_MAL_FORMATO, f"Carácter inesperado '{ch}'. Solo se permiten dígitos, un punto decimal y exponente e/E."))

        return (True, None)

    def _scan_keyword_or_ident(self):
        line, col, _ = self.s.location()
        buf = []
        while not self.s.eof() and (self.s.peek().isalnum() or self.s.peek() == "_"):
            buf.append(self.s.advance())
        word = "".join(buf)
        up = word.upper()
        if up in self.keywords:
            tok = Token(self.keywords[up], word, line, col)
            self.reporter.inc_tokens()
            yield ("TOKEN", tok)
        else:
            err = LexError(
                code=LexErrorCode.IDENT_NO_RECONOCIDO,
                line=line, col=col, lexeme=word,
                hint=HINTS[LexErrorCode.IDENT_NO_RECONOCIDO]
            )
            yield ("ERROR", err)
            self._panic_recover()

    def _panic_recover(self):
        while not self.s.eof():
            ch = self.s.peek()
            if ch in self.SYNC_SET:
                return
            self.s.advance()
