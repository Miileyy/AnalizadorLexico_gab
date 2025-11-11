"""
parser.py – Analizador sintáctico descendente recursivo (LL(1)) para JSON simplificado.

Gramática base (enunciado Tarea 2):

    json           → element EOF
    element        → object | array
    array          → '[' element-list ']' | '[]'
    element-list   → element-list ',' element | element
    object         → '{' attributes-list '}' | '{}'
    attributes-list→ attributes-list ',' attribute | attribute
    attribute      → attribute-name ':' attribute-value
    attribute-name → string
    attribute-value→ element | string | number | true | false | null

El profe dejó intencionalmente recursión por izquierda en:

    element-list    → element-list ',' element | element
    attributes-list → attributes-list ',' attribute | attribute

Para poder implementar un análisis descendente recursivo LL(1),
reescribimos mentalmente estas producciones eliminando la recursión por izquierda:

    element-list    → element (',' element)*
    attributes-list → attribute (',' attribute)*

La sintaxis del lenguaje NO cambia; solo cambiamos la forma de la gramática para el parser.
"""

from dataclasses import dataclass
from typing import Iterable, Optional, Set

# Importamos las clases y enums del lexer ya existente
# Ajusta estos imports si tu estructura cambia, pero con el proyecto actual deberían funcionar:
#
#   json-lexer/
#       programa.py
#       parser.py   <-- ESTE ARCHIVO
#       lexer/
#           __init__.py
#           lexer.py
#           token.py
#           ...
#
from lexer.token import Token, TokenType  # type: ignore
from lexer.lexer import Lexer  # type: ignore


# ---------------------------------------------------------------------------
#  Definición de error sintáctico (propio del parser)
# ---------------------------------------------------------------------------

@dataclass
class SyntaxErrorInfo:
    message: str
    line: int
    col: int
    found: TokenType


# ---------------------------------------------------------------------------
#  Conjuntos de sincronización (panic mode)
# ---------------------------------------------------------------------------

# Conjunto general "grueso" para sincronización
SYNC_GENERAL: Set[TokenType] = {
    TokenType.L_LLAVE,
    TokenType.R_LLAVE,
    TokenType.L_CORCHETE,
    TokenType.R_CORCHETE,
    TokenType.COMA,
    TokenType.DOS_PUNTOS,
    TokenType.EOF,
}

# Conjuntos FOLLOW aproximados por no terminal
FOLLOW_JSON: Set[TokenType] = {TokenType.EOF}

# Un elemento puede aparecer dentro de:
#   - un array: antes de COMA o R_CORCHETE
#   - un objeto (como valor): antes de COMA o R_LLAVE
#   - la raíz json: antes de EOF
FOLLOW_ELEMENT: Set[TokenType] = {
    TokenType.COMA,
    TokenType.R_CORCHETE,
    TokenType.R_LLAVE,
    TokenType.EOF,
}

FOLLOW_OBJECT: Set[TokenType] = FOLLOW_ELEMENT
FOLLOW_ARRAY: Set[TokenType] = FOLLOW_ELEMENT

# Una lista de atributos termina antes de '}' o EOF
FOLLOW_ATTRIBUTES_LIST: Set[TokenType] = {
    TokenType.R_LLAVE,
    TokenType.EOF,
}

# Un atributo termina antes de COMA, '}' o EOF
FOLLOW_ATTRIBUTE: Set[TokenType] = {
    TokenType.COMA,
    TokenType.R_LLAVE,
    TokenType.EOF,
}

# Un valor de atributo termina donde termina el atributo
FOLLOW_ATTRIBUTE_VALUE: Set[TokenType] = FOLLOW_ATTRIBUTE.copy()


# ---------------------------------------------------------------------------
#  Clase Parser
# ---------------------------------------------------------------------------

class Parser:
    """
    Parser LL(1) recursivo-descendente para la gramática simplificada de JSON.

    Uso típico:

        stream = InputStream(texto)
        reporter = ErrorReporter(...)
        lexer = Lexer(stream, reporter)
        parser = Parser(lexer)

        ok = parser.parse()

        if ok:
            print("JSON sintácticamente correcto")
        else:
            parser.print_syntax_errors()

    Este parser SOLO valida la estructura sintáctica y registra errores.
    No construye aún un AST; eso se podría agregar en una fase futura.
    """

    def __init__(self, lexer: Lexer):
        self.lexer = lexer
        # Iterador de tokens, filtrando solo los de tipo "TOKEN"
        self._token_iter = self._token_generator()
        # Token actual (lookahead)
        self.current: Token = self._next_token()

        # Errores sintácticos encontrados
        self.syntax_errors: list[SyntaxErrorInfo] = []
        self.had_errors: bool = False

    # ----------------------------
    #  Iteración de tokens
    # ----------------------------

    def _token_generator(self) -> Iterable[Token]:
        """
        Envuelve lexer.tokenize() y expone solo objetos Token,
        ignorando las tuplas ("ERROR", LexError) que el lexer pueda generar.
        """
        for kind, obj in self.lexer.tokenize():
            if kind == "TOKEN":
                yield obj
            else:
                # Los errores léxicos ya fueron manejados / almacenados por el ErrorReporter.
                # El parser no los procesa aquí.
                continue

    def _next_token(self) -> Token:
        """
        Avanza al siguiente token.
        Si por algún motivo el iterador se agota, devuelve un EOF sintético.
        (En principio, el Lexer siempre emite un EOF real al final.)
        """
        try:
            return next(self._token_iter)
        except StopIteration:
            # EOF sintético por seguridad
            return Token(TokenType.EOF, "", line=0, col=0)

    def advance(self) -> None:
        """Consume el token actual y pasa al siguiente."""
        if self.current.type == TokenType.EOF:
            # Ya estamos en EOF, no avanzamos más.
            return
        self.current = self._next_token()

    def lookahead_type(self) -> TokenType:
        """Devuelve el tipo del token actual (lookahead)."""
        return self.current.type

    # ----------------------------
    #  Manejo de errores
    # ----------------------------

    def error(self, message: str) -> None:
        """Registra un error sintáctico en la posición del token actual."""
        self.had_errors = True
        err = SyntaxErrorInfo(
            message=message,
            line=self.current.line,
            col=self.current.col,
            found=self.current.type,
        )
        self.syntax_errors.append(err)

    def sync(self, follow_set: Set[TokenType]) -> None:
        """
        Modo pánico:
        Avanza tokens hasta encontrar uno del conjunto de sincronización (follow_set)
        o hasta EOF. También respeta un conjunto general SYNC_GENERAL.
        """
        while (
            self.current.type not in follow_set
            and self.current.type not in SYNC_GENERAL
            and self.current.type != TokenType.EOF
        ):
            self.advance()
        # No consumimos el token de sincronización; lo deja para que
        # la función llamante decida qué hacer.

    def match(self, expected: TokenType, follow_set: Set[TokenType]) -> bool:
        """
        Verifica que el token actual sea del tipo esperado.
        Si coincide, consume el token y devuelve True.
        Si NO coincide, registra error, entra en modo pánico y devuelve False.
        """
        if self.current.type == expected:
            self.advance()
            return True

        msg = (
            f"Se esperaba {expected.name} pero se encontró {self.current.type.name}."
        )
        self.error(msg)
        self.sync(follow_set)
        return False

    # ----------------------------
    #  Punto de entrada público
    # ----------------------------

    def parse(self) -> bool:
        """
        Punto de entrada de alto nivel.
        Implementa: json → element EOF

        Retorna True si NO hubo errores sintácticos, False en caso contrario.
        """
        self.json()
        # Si después de intentar parsear json no estamos en EOF, hay basura extra.
        if self.current.type != TokenType.EOF:
            self.error(
                "Se encontraron tokens adicionales después del elemento raíz del JSON."
            )
        return not self.had_errors

    def print_syntax_errors(self) -> None:
        """
        Imprime un resumen legible de los errores sintácticos en la consola.
        """
        if not self.had_errors:
            print("JSON sintácticamente correcto (sin errores sintácticos).")
            return

        print("Se encontraron errores sintácticos:")
        for e in self.syntax_errors:
            print(
                f"  - linea={e.line}, col={e.col}: {e.message} "
                f"(token encontrado: {e.found.name})"
            )

    # ----------------------------
    #  Reglas de la gramática
    # ----------------------------

    # json → element EOF
    def json(self) -> None:
        if self.current.type in (TokenType.L_LLAVE, TokenType.L_CORCHETE):
            self.element()
            # El EOF se verifica en parse()
        else:
            self.error(
                "Se esperaba un objeto '{' o un arreglo '[' al inicio del JSON."
            )
            self.sync(FOLLOW_JSON)

    # element → object | array
    def element(self) -> None:
        t = self.current.type
        if t == TokenType.L_LLAVE:
            self.object()
        elif t == TokenType.L_CORCHETE:
            self.array()
        else:
            self.error(
                "Se esperaba un objeto '{' o un arreglo '[' como elemento."
            )
            self.sync(FOLLOW_ELEMENT)

    # object → '{' attributes-list '}' | '{}'
    def object(self) -> None:
        # Debe empezar con '{'
        if not self.match(TokenType.L_LLAVE, FOLLOW_OBJECT):
            return  # intentamos continuar desde el caller

        # Caso objeto vacío: "{}"
        if self.current.type == TokenType.R_LLAVE:
            self.advance()
            return

        # Caso con lista de atributos
        self.attributes_list()

        # Debe cerrar con '}'
        if not self.match(TokenType.R_LLAVE, FOLLOW_OBJECT):
            # Si falla, ya se sincronizó internamente
            return

    # attributes-list → attribute (',' attribute)*
    def attributes_list(self) -> None:
        self.attribute()

        # Cero o más ", attribute"
        while self.current.type == TokenType.COMA:
            # Consumimos la coma
            self.advance()

            # Si lo siguiente es '}', entonces hay una coma final no permitida
            if self.current.type == TokenType.R_LLAVE:
                self.error("No se permite una coma final después del último atributo.")
                break

            self.attribute()

    # attribute → attribute-name ':' attribute-value
    # attribute-name → string
    def attribute(self) -> None:
        # attribute-name: string (permitimos LITERAL_CADENA y LITERAL_CADENA_VACIA)
        if self.current.type in (
            TokenType.LITERAL_CADENA,
            TokenType.LITERAL_CADENA_VACIA,
        ):
            self.advance()
        else:
            self.error(
                "Se esperaba un literal de cadena como nombre de atributo."
            )
            self.sync(FOLLOW_ATTRIBUTE)
            return

        # Debe seguir ':'
        if not self.match(TokenType.DOS_PUNTOS, FOLLOW_ATTRIBUTE):
            return

        # Ahora el valor
        self.attribute_value()

    # attribute-value → element | string | number | true | false | null
    def attribute_value(self) -> None:
        t = self.current.type

        # element (object | array)
        if t in (TokenType.L_LLAVE, TokenType.L_CORCHETE):
            self.element()
            return

        # string
        if t in (TokenType.LITERAL_CADENA, TokenType.LITERAL_CADENA_VACIA):
            self.advance()
            return

        # number
        if t == TokenType.LITERAL_NUM:
            self.advance()
            return

        # true / false / null
        if t in (TokenType.PR_TRUE, TokenType.PR_FALSE, TokenType.PR_NULL):
            self.advance()
            return

        # Si no coincide con nada
        self.error(
            "Se esperaba un valor válido (objeto, arreglo, cadena, número, "
            "true, false o null) como valor de atributo."
        )
        self.sync(FOLLOW_ATTRIBUTE_VALUE)

    # array → '[' element-list ']' | '[]'
    def array(self) -> None:
        # Debe empezar con '['
        if not self.match(TokenType.L_CORCHETE, FOLLOW_ARRAY):
            return

        # Caso array vacío: "[]"
        if self.current.type == TokenType.R_CORCHETE:
            self.advance()
            return

        # Caso con elementos
        self.element_list()

        # Debe cerrar con ']'
        if not self.match(TokenType.R_CORCHETE, FOLLOW_ARRAY):
            return

    # element-list → element (',' element)*
    def element_list(self) -> None:
        self.element()

        # Cero o más ", element"
        while self.current.type == TokenType.COMA:
            self.advance()

            # Si viene ']', coma final no permitida
            if self.current.type == TokenType.R_CORCHETE:
                self.error(
                    "No se permite una coma final después del último elemento del arreglo."
                )
                break

            self.element()

if __name__ == "__main__":
    """
    Prueba del parser leyendo un archivo real.

    Espera encontrar el archivo:
        ejemplo/fuente.txt
    relativo a la carpeta del proyecto (json-lexer).
    """

    from lexer.input_stream import InputStream  # type: ignore
    from lexer.error_reporter import ErrorReporter  # type: ignore

    # 1) Leer el archivo de ejemplo
    with open("ejemplo/fuente.txt", "r", encoding="utf-8") as f:
        text = f.read()

    # 2) Crear InputStream, ErrorReporter y Lexer
    stream = InputStream(text)
    reporter = ErrorReporter(ansi=True)
    lexer = Lexer(stream, reporter)

    # 3) Crear el Parser y ejecutar el análisis sintáctico
    parser = Parser(lexer)
    ok = parser.parse()

    # 4) Reportar errores léxicos (del lexer)
    if reporter.has_errors():
        print("Hubo errores léxicos:")
        for e in reporter._errors:
            reporter.print_console(e)

    # 5) Reportar errores sintácticos (del parser)
    if not ok:
        parser.print_syntax_errors()
    else:
        if not reporter.has_errors():
            print("JSON léxica y sintácticamente correcto.")
        else:
            print("JSON sintácticamente correcto (pero con errores léxicos).")


"""
   #PARA HACER PRUEBAS:
if __name__ == "__main__":
    # Este bloque es solo para pruebas rápidas ejecutando:
    #   python parser.py
    #
    # Ajusta la ruta al archivo JSON de prueba si lo deseas.

    from lexer.input_stream import InputStream  # type: ignore
    from lexer.error_reporter import ErrorReporter  # type: ignore

    # Texto de ejemplo simple (podrías cargar desde un archivo)
    sample = '{"a": "1", "b": true, "c": [], "d": "123.45", "e": null}'

    stream = InputStream(sample)
    reporter = ErrorReporter(ansi=True)
    lexer = Lexer(stream, reporter)

    parser = Parser(lexer)
    ok = parser.parse()

    if ok and not reporter.has_errors():
        print("JSON léxica y sintácticamente correcto.")
    else:
        if reporter.has_errors():
            print("Hubo errores léxicos:")
            for e in reporter._errors:
                reporter.print_console(e)
        if not ok:
            parser.print_syntax_errors()
"""

