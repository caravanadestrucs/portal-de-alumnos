# Formulario normalizado (correos y contraseñas)

Archivo original: `boletas/Formulario sin título.csv`
Salida: `boletas/Formulario_sin_titulo_normalizado.csv` (permanece ignorado por Git: contiene contraseñas).

**Regla aplicada:** se deduplicó y normalizó el texto. **No se cargó nada a la plataforma todavía.**

## Resultados

- Filas originales: **85**
- Filas normalizadas: **63**
- Duplicados eliminados: **22**
- Casos con contraseñas distintas para el mismo correo: **5** → se conservó la respuesta **más reciente** (la que el alumno quiere usar)
- Sin número de control válido: **49** (en el original figuraban como `0` o vacío)
- Sin correo: 0
- Sin carrera recognizable: 0

## Normalización aplicada

- Nombres y apellidos: sin acentos, espacios simples, MAYÚSCULAS.
- Correo: minúsculas, sin espacios; se quitó el `0` final accidental en la parte local (`xochitl0@…` → `xochitl@…`).
- Número de control: solo dígitos; `0`/vacío se dejó vacío.
- Carrera: mapeada a código (`ISC`, `ENF`, `CON`, `DER`, `PED`, `DEP`, `PSI`) y nombre canónico.
- Contraseña: se conservó el valor literal (sin mostrarlo en este informe).

## Criterio de dedupe

Clave = correo normalizado (o nombre completo si faltara correo). Cuando había varias respuestas, se eligió la de **fecha/hora más reciente**; en empate, la que tenía número de control.

## Pendiente

Aplicar correos y contraseñas a los alumnos ya existentes, buscándolos por **nombre normalizado** (no por número de control, porque 49 no tienen). No crear alumnos nuevos sin confirmación.
