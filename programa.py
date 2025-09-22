import argparse, os
from lexer.input_stream import InputStream
from lexer.lexer import Lexer
from lexer.printer import PrettyPrinter
from lexer.error_reporter import ErrorReporter

DEFAULT_IN  = "ejemplo/entrada.txt"
DEFAULT_OUT = "ejemplo/salida.txt"

def main():
    parser = argparse.ArgumentParser(
        description="Analizador léxico (JSON simplificado) con pretty-print y recuperación de errores."
    )
    parser.add_argument("--in",  dest="infile",  default=DEFAULT_IN,
                        help=f"Ruta del archivo de entrada (por defecto: {DEFAULT_IN})")
    parser.add_argument("--out", dest="outfile", default=None,
                        help="Ruta del archivo de salida. Si se omite, se autogenera.")
    parser.add_argument("--ansi-errors", action="store_true", help="Muestra errores en color en consola (ANSI).")
    args = parser.parse_args()

    if args.outfile is None:
        if os.path.normpath(args.infile) == os.path.normpath(DEFAULT_IN):
            args.outfile = DEFAULT_OUT
        else:
            in_dir = os.path.dirname(args.infile) or "."
            base = os.path.splitext(os.path.basename(args.infile))[0]
            args.outfile = os.path.join(in_dir, f"salida_{base}.txt")

    out_dir = os.path.dirname(args.outfile)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(args.infile, "r", encoding="utf-8") as f:
        text = f.read()

    stream = InputStream(text)
    reporter = ErrorReporter(ansi=args.ansi_errors)
    lexer = Lexer(stream, reporter)
    printer = PrettyPrinter()

    for kind, payload in lexer.tokenize():
        if kind == "TOKEN":
            token = payload
            printer.feed_token(token)
        elif kind == "ERROR":
            err = payload
            reporter.add(err)
            err_line = reporter.format_error_inline(err)
            printer.feed_error_line(err_line)
            reporter.print_console(err)

    final_chunk = printer.flush()
    file_text = "".join(printer.out)
    if final_chunk:
        file_text += final_chunk

    summary_lines = reporter.summary_lines()
    if summary_lines:
        if file_text and not file_text.endswith("\n"):
            file_text += "\n"
        file_text += "\n\n\n" + "\n".join(summary_lines) + "\n"

    with open(args.outfile, "w", encoding="utf-8") as f:
        f.write(file_text)

if __name__ == "__main__":
    main()
