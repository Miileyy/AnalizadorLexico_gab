"""
programa.py – Orquestador del analizador léxico + sintáctico
para el lenguaje JSON simplificado.

Uso desde consola:

    python programa.py --in ejemplo/fuente.txt --out ejemplo/salida_fuente.txt
    python programa.py --in ejemplo/fuente.txt          # genera salida_fuente.txt
    python programa.py --in ejemplo/fuente.txt --ansi-errors

Hace dos cosas:

1) Análisis LÉXICO
   - Usa Lexer + ErrorReporter + PrettyPrinter.
   - Escribe al archivo de salida:
        * los tokens (pretty-print),
        * los errores léxicos inline,
        * el resumen final (# RESUMEN ...).

2) Análisis SINTÁCTICO
   - Usa Parser (parser.py) sobre el mismo texto.
   - Imprime en consola si el JSON es sintácticamente correcto
     o muestra los errores sintácticos encontrados.
"""

import argparse
import os
from typing import Optional

from lexer.input_stream import InputStream
from lexer.lexer import Lexer
from lexer.error_reporter import ErrorReporter
from lexer.printer import PrettyPrinter
from parser import Parser


def run_lexical_analysis(text: str, out_path: str, ansi_errors: bool) -> ErrorReporter:
    """
    Ejecuta el análisis léxico sobre 'text', escribiendo la salida
    al archivo 'out_path' usando PrettyPrinter.

    Devuelve el ErrorReporter usado (para saber si hubo errores).
    """
    stream = InputStream(text)
    reporter = ErrorReporter(ansi=ansi_errors)
    lexer = Lexer(stream, reporter)
    printer = PrettyPrinter()

    # Recorremos tokens/errores y llenamos printer.out
    for kind, obj in lexer.tokenize():
        if kind == "TOKEN":
            tok = obj
            printer.feed_token(tok)
        else:  # kind == "ERROR"
            err = obj
            reporter.add(err)
            # Línea corta de error inline para el archivo
            inline = reporter.format_error_inline(err)
            printer.feed_error_line(inline)
            # Opcional: también mostramos en consola si se pidió ANSI
            if ansi_errors:
                reporter.print_console(err)

    # Aseguramos que la última línea pendiente se guarde en out
    last_line: Optional[str] = printer.flush()
    if last_line is not None:
        printer.out.append(last_line)

    # Escribimos todo al archivo de salida
    with open(out_path, "w", encoding="utf-8") as f:
        # 1) Pretty-print de tokens + errores inline
        for line in printer.out:
            f.write(line)

        f.write("\n")
        # 2) Resumen final
        for line in reporter.summary_lines():
            f.write(line + "\n")

    return reporter


def run_syntax_analysis(text: str, ansi_errors: bool) -> None:
    """
    Ejecuta el análisis sintáctico (Parser) sobre 'text' y
    muestra el resultado en consola.
    """
    stream = InputStream(text)
    reporter = ErrorReporter(ansi=ansi_errors)
    lexer = Lexer(stream, reporter)
    syntax_parser = Parser(lexer)

    ok = syntax_parser.parse()

    # Primero, si hubo errores léxicos en esta pasada, los mostramos
    if reporter.has_errors():
        print("Hubo errores léxicos durante el análisis sintáctico:")
        for e in reporter._errors:
            reporter.print_console(e)

    # Luego, errores sintácticos (si los hay)
    if not ok:
        syntax_parser.print_syntax_errors()
    else:
        # No hubo errores sintácticos
        if not reporter.has_errors():
            print("JSON léxica y sintácticamente correcto.")
        else:
            print("JSON sintácticamente correcto (pero con errores léxicos).")


def main():
    parser = argparse.ArgumentParser(
        description="Analizador léxico + sintáctico para JSON simplificado."
    )

    parser.add_argument(
        "--in",
        dest="infile",
        required=True,
        help="Ruta del archivo fuente de entrada (JSON simplificado).",
    )
    parser.add_argument(
        "--out",
        dest="outfile",
        required=False,
        help="Ruta del archivo de salida para el análisis léxico.",
    )
    parser.add_argument(
        "--ansi-errors",
        dest="ansi_errors",
        action="store_true",
        help="Muestra errores léxicos en consola con colores ANSI.",
    )

    args = parser.parse_args()

    in_path = args.infile
    out_path = args.outfile
    ansi_errors = args.ansi_errors

    if not os.path.isfile(in_path):
        raise SystemExit(f"El archivo de entrada no existe: {in_path}")

    # Si no se especifica --out, generamos salida_<nombre>.txt junto al fuente
    if out_path is None:
        base = os.path.basename(in_path)
        name, _ = os.path.splitext(base)
        out_path = os.path.join(os.path.dirname(in_path), f"salida_{name}.txt")

    # Leemos el fuente completo
    with open(in_path, "r", encoding="utf-8") as f:
        text = f.read()

    # 1) Análisis léxico -> archivo de salida
    run_lexical_analysis(text, out_path, ansi_errors)

    # 2) Análisis sintáctico -> mensajes en consola
    run_syntax_analysis(text, ansi_errors)


if __name__ == "__main__":
    main()
