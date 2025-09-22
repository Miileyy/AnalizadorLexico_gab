# json-lexer — Analizador léxico (JSON simplificado)

Analizador léxico educativo escrito en **Python** que tokeniza un **JSON simplificado** desde `entrada.txt` y escribe los **componentes léxicos** en `salida.txt`, con **recuperación de errores**, **resumen** al final y un **pretty-printer** que indenta la salida de forma consistente.

> Proyecto pensado para cursos de **Compiladores y Lenguajes de Bajo Nivel** separación por módulos (stream, lexer, tokens, reporter y printer), DFA manual, maximal‑munch y pánico controlado para recuperación.

---

## Estructura de carpetas

```
json-lexer/
├─ programa.py                # CLI: orquesta el flujo (lee entrada, tokeniza, imprime salida y resumen)
├─ lexer/
│  ├─ __init__.py             # paquete
│  ├─ input_stream.py         # InputStream (posiciones, peek/advance, manejo de BOM/whitespace)
│  ├─ token.py                # TokenType y Token
│  ├─ errors.py               # Catálogo de errores léxicos + hints
│  ├─ error_reporter.py       # Consola (ANSI), formatos inline y resumen
│  ├─ lexer.py                # **El lexer**: DFA manual con reglas para cada token
│  └─ printer.py              # Pretty-printer para tokens/errores (indentación autónoma)
├─ ejemplo/
│  ├─ entrada.txt             # ejemplo simple
│  ├─ entrada_casos.txt       # muchos casos válidos y de error
│  └─ salida*.txt             # salidas generadas (no versionar en el repo si no querés)
└─ tests/                     # (opcional) pruebas automatizadas
```

---

## Qué reconoce el lexer

### 1) Símbolos estructurales

* `[` → `L_CORCHETE`  ·  `]` → `R_CORCHETE`
* `{` → `L_LLAVE`     ·  `}` → `R_LLAVE`
* `,` → `COMA`        ·  `:` → `DOS_PUNTOS`

### 2) Palabras reservadas (case‑insensitive, **sin comillas**)

* `TRUE` → `PR_TRUE`
* `FALSE` → `PR_FALSE`
* `NULL` → `PR_NULL`

> `true`, `TrUe`, `TRUE`… todas mapean al mismo token. **Si están entre comillas** son `LITERAL_CADENA`.

### 3) Literales de cadena (entre comillas)

* `""` → `LITERAL_CADENA_VACIA`
* `"a…"` → `LITERAL_CADENA` (debe **iniciar con letra**; interior libre hasta la comilla de cierre; sin escapes por ahora)

### 4) Literales numéricos (entre comillas)

Se aceptan enteros, decimales y notación científica con signo opcional:

```
[+-]?[0-9]+(\.[0-9]+)?((e|E)(+|-)?[0-9]+)?
```

Ejemplos válidos: `"0"`, `"-0"`, `"12"`, `"+12"`, `"12.5"`, `"-0.7"`, `"3.1415"`, `"6E10"`, `"-2.3e-4"`, `"+5e+8"` → `LITERAL_NUM`.

> **Nota**: por diseño (y para coincidir con la expresión), **no** se aceptan `.5`/`-.5` (debe haber al menos un dígito **antes** del punto).

---

## Políticas de error y recuperación

* Se intenta **seguir** tras cada error (modo pánico): el lexer consume hasta un símbolo de sincronización `{ } [ ] , : "` o salto de línea.
* Los errores se insertan **inline** (formato minimal) en la salida de tokens y **detallados** en el **resumen** al final.
* En consola, con `--ansi-errors`, los errores se muestran **en rojo** con **pistas** (ayuda al debugging).

### Catálogo de errores

* `CARACTER_NO_RECONOCIDO` — símbolo fuera del alfabeto.
* `CADENA_NO_CERRADA` — se abrió `"` pero no se cerró antes de fin de línea/archivo.
* `CADENA_INICIA_CARACTER_INVALIDO` — un literal entre comillas debe iniciar con **letra** (cadena) o **dígito/signo** (número).
* `IDENT_NO_RECONOCIDO` — palabra sin comillas que no es `TRUE|FALSE|NULL`.
* **Números**:

  * `NUMERO_MAL_FORMATO` — formato general inválido (caracteres extra, espacios, faltan dígitos, solo `+/-`, etc.).
  * `NUMERO_MAL_DECIMAL` — `.` sin dígitos a la derecha (ej.: `"95."`).
  * `NUMERO_MAL_EXP` — exponente sin dígitos (ej.: `"2e"`, `"2E+"`).

---

## Pretty‑printer (salida indentada)

La salida **no intenta validar** la estructura JSON (eso es trabajo del parser), pero imprime:

* `L_LLAVE`/`L_CORCHETE` → nueva línea y **incrementa indentación**.
* `R_LLAVE`/`R_CORCHETE` → **decrementa** indent (nunca por debajo de 0) y nueva línea.
* `COMA` → fin de línea.
* `DOS_PUNTOS`, literales y `PR_*` → en la **misma línea**.
* `ERROR(...) inline` → línea en blanco antes, formato minimal: `tipo=... lexema="..."`.
* **Resumen**: tres saltos de línea y bloque `# RESUMEN` con totales y detalles.

> Si el archivo está mal balanceado (por ejemplo, más `}` que `{`), el **lexer** igualmente imprimirá tokens; la indentación se mantendrá **no negativa**. La validación de balance/matching es propia de un *parser*.

---

## Requisitos

* Python **3.9+** (probado en 3.10/3.11).
* No hay dependencias externas.

---

## Uso (PowerShell en Windows)

Desde la carpeta del proyecto `json-lexer/`:

```powershell
# Caso simple
py .\programa.py --in .\ejemplo\entrada.txt --out .\ejemplo\salida.txt --ansi-errors

# Casos amplios (válidos + errores)
py .\programa.py --in .\ejemplo\entrada_casos.txt --out .\ejemplo\salida_casos.txt --ansi-errors

# Solo números (válidos + errores)
py .\programa.py --in .\ejemplo\entrada_nums.txt --out .\ejemplo\salida_nums.txt --ansi-errors
```

### Linux / macOS (bash/zsh)

```bash
python3 programa.py --in ejemplo/entrada.txt --out ejemplo/salida.txt --ansi-errors
```

> Las rutas de entrada/salida se pasan **por CLI** con `--in` y `--out`. Son **obligatorias**.

---

## Ejecutar desde VS Code

1. Abre la carpeta `json-lexer/` en VS Code.
2. Instala la extensión **Python** (si no la tienes).
3. Crea `.vscode/launch.json` con una configuración de ejecución:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Run json-lexer (entrada.txt)",
      "type": "python",
      "request": "launch",
      "program": "${workspaceFolder}/programa.py",
      "console": "integratedTerminal",
      "args": [
        "--in", "${workspaceFolder}/ejemplo/entrada.txt",
        "--out", "${workspaceFolder}/ejemplo/salida.txt",
        "--ansi-errors"
      ]
    }
  ]
}
```

4. Presiona **F5** o el botón de **Run and Debug**.

> También puedes abrir el **terminal integrado** y ejecutar los mismos comandos de la sección anterior.

---

## Decisiones de diseño y diferencias con JSON estándar

* **Strings**: sin secuencias de escape (`\"`, `\n`, `\uXXXX`) por ahora. Si aparece `"` dentro de una cadena, el lexer lo considera parte del contenido (no soporta escapes) y podría provocar `CADENA_NO_CERRADA` si no hay comillas de cierre reales en la misma línea.
* **Números**: siguen la expresión previa; no se permite `.5`/`-.5` (se puede habilitar fácilmente si la cátedra lo pide).
* **Keywords**: `TRUE|FALSE|NULL` son case‑insensitive y **solo** sin comillas.
* **Validación estructural** (matching de `[]` y `{}`) no es responsabilidad del lexer; eso corresponde al parser. El pretty‑printer evita indentación negativa, pero no “corrige” estructura inválida.

---

## Extender el proyecto

* **Nuevos tokens**: define un `TokenType`, agrega regla en `lexer.py` y, opcionalmente, comportamiento en `printer.py`.
* **Más errores**: añade códigos en `errors.py` y emite `LexError` desde el punto del DFA que corresponda.
* **Escapes de string**: crea un sub‑estado `IN_STRING` que trate `\\` y `\"`, y usa una máquina por caracteres (no solo “leer hasta la comilla”).

---

## Pruebas

* `ejemplo/entrada_casos.txt` mezcla entradas **correctas** e **incorrectas** (incluye todos los errores contemplados).
* `ejemplo/entrada_nums.txt` estresa el reconocimiento numérico (enteros, decimales y exponentes) y los mensajes de error.

> Consejo: agrega un `tests/` con *snapshots* (golden files) y un script simple que compare `salida*.txt` con tus expected.

---

## Preguntas frecuentes

**¿Por qué `"true"` se tokeniza como `LITERAL_CADENA` y no como `PR_TRUE`?**

Porque las keywords solo valen **sin comillas**; con comillas son cadenas.

**¿Qué pasa si hay `#` o comentarios?**

No hay comentarios en el lenguaje: `#` cae en `CARACTER_NO_RECONOCIDO`.

**¿Soporta Unicode en nombres de cadena?**

Sí: `str.isalpha()` en Python reconoce letras Unicode como letras válidas de arranque.

---

## Licencia
no hay. Gracias :)
