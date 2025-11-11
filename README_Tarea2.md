Tarea 2 – Analizador Sintáctico (Parser LL(1)) para JSON simplificado
====================================================================

Este archivo documenta la Tarea 2 del proyecto de Compiladores y Lenguajes de Bajo Nivel.

La Tarea 1 (analizador léxico) ya está descrita en readme.md.  
Aquí se explica qué se agregó para el análisis sintáctico y cómo ejecutarlo.

--------------------------------------------------------------------
1. Objetivo de la Tarea 2
--------------------------------------------------------------------

Implementar un analizador sintáctico descendente recursivo (LL(1)) 
para un lenguaje de JSON simplificado, reutilizando el analizador léxico existente.

El parser debe:

- Leer un archivo fuente (JSON simplificado).
- Verificar si es sintácticamente correcto según la gramática dada.
- Manejar errores con panic mode y conjuntos de sincronización.
- Continuar el análisis después de errores para reportar más de uno.

--------------------------------------------------------------------
2. Archivos relevantes de la Tarea 2
--------------------------------------------------------------------

parser.py
  Implementa la clase Parser (LL(1) recursivo-descendente).
  Contiene:
  - métodos para cada no terminal: json, element, object, array,
    element_list, attributes_list, attribute, attribute_value.
  - manejo de errores sintácticos y recuperación en modo pánico.
  - conjuntos FOLLOW_* aproximados por no terminal.

programa.py
  Orquesta todo el flujo:
  1. Ejecuta el análisis léxico (Tarea 1) y genera un archivo de salida con:
     - tokens pretty-printed,
     - errores léxicos inline,
     - resumen final.
  2. Ejecuta el análisis sintáctico (Tarea 2) sobre el mismo texto y 
     muestra en consola si el JSON es sintácticamente correcto.

ejemplo/fuente.txt
  Archivo de ejemplo con un JSON simplificado válido que se usa para pruebas.

--------------------------------------------------------------------
3. Gramática utilizada (BNF simplificada)
--------------------------------------------------------------------

json           → element EOF
element        → object | array
array          → '[' element-list ']' | '[]'
element-list   → element-list ',' element | element
object         → '{' attributes-list '}' | '{}'
attributes-list→ attributes-list ',' attribute | attribute
attribute      → attribute-name ':' attribute-value
attribute-name → string
attribute-value→ element | string | number | true | false | null

El parser usa la misma idea, pero internamente resuelve la recursión por izquierda:

element-list    → element (',' element)*
attributes-list → attribute (',' attribute)*

Esto permite implementar el parser como LL(1) recursivo-descendente, 
sin cambiar el lenguaje.

--------------------------------------------------------------------
4. Manejo de errores (panic mode)
--------------------------------------------------------------------

Cuando el parser encuentra un token inesperado:

- Registra un SyntaxErrorInfo con:
  - mensaje,
  - línea y columna,
  - token encontrado.

- Entra en modo pánico con sync(follow_set):
  - avanza tokens hasta encontrar uno del conjunto de sincronización apropiado (FOLLOW aproximado),
  - o hasta EOF.

- También se usa un conjunto general SYNC_GENERAL con tokens como { } [ ] , : EOF.

De este modo, el parser no se detiene en el primer error, sino que puede reportar varios.

--------------------------------------------------------------------
5. Cómo ejecutar el proyecto (formas de uso)
--------------------------------------------------------------------

IMPORTANTE:
Antes de ejecutar, asegurarse de estar dentro de la carpeta raíz del proyecto:
C:\Users\<usuario>\OneDrive\Documentos\json-lexer

--------------------------------------------------
FORMA 1 – La más simple (recomendada para todos)
--------------------------------------------------

Ejecutar el comando básico:

python programa.py

Este comando:
- Busca automáticamente el archivo ejemplo/fuente.txt.
- Genera el archivo de salida ejemplo/salida_fuente.txt.
- Muestra en pantalla si el JSON es sintácticamente correcto.

Ejemplo de salida:

JSON léxica y sintácticamente correcto.

--------------------------------------------------
FORMA 2 – Especificando archivo de entrada
--------------------------------------------------

python programa.py --in ejemplo/fuente.txt

Hace lo mismo que la forma 1, pero permite indicar el archivo exacto.  
El archivo de salida se genera automáticamente con el nombre "salida_<nombre>.txt".

Ejemplo:
- Entrada: ejemplo/fuente.txt
- Salida:  ejemplo/salida_fuente.txt

--------------------------------------------------
FORMA 3 – Especificando archivo de entrada y salida
--------------------------------------------------

python programa.py --in ejemplo/fuente.txt --out ejemplo/salida_fuente.txt

Permite definir manualmente el archivo de salida.

--------------------------------------------------
FORMA 4 – Mostrando errores léxicos en color (ANSI)
--------------------------------------------------

python programa.py --in ejemplo/fuente.txt --out ejemplo/salida_fuente.txt --ansi-errors

Esta versión muestra los errores léxicos en consola con colores (rojo/amarillo).  
Ideal para depuración o demostración visual en clase.

--------------------------------------------------
FORMA 5 – Pruebas directas del parser (opcional)
--------------------------------------------------

python parser.py

Ejecuta directamente el parser sobre el archivo de ejemplo por defecto.  
Es útil para probar solamente la parte sintáctica.

--------------------------------------------------------------------
6. Mensajes posibles al ejecutar
--------------------------------------------------------------------

El programa puede mostrar uno de los siguientes resultados en consola:

- JSON léxica y sintácticamente correcto.
  (No se encontraron errores)

- JSON sintácticamente correcto (pero con errores léxicos).
  (Hubo errores en los tokens, pero la estructura es válida)

- Se encontraron errores sintácticos:
    - linea=4, col=15: Se esperaba un valor válido (...) (token encontrado: COMA)
  (Lista detallada de los errores hallados)

--------------------------------------------------------------------
7. Resumen final
--------------------------------------------------------------------

- La Tarea 1 construyó un analizador léxico modular para JSON simplificado.
- La Tarea 2 agrega:
  - parser.py → parser LL(1) recursivo con panic mode.
  - una versión mejorada de programa.py que integra lexer + parser.
- El proyecto ahora:
  - tokeniza la entrada,
  - reporta errores léxicos y sintácticos,
  - y permite probar fácilmente con distintos archivos fuente.

--------------------------------------------------------------------
