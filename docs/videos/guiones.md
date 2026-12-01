# Guiones de video tutorial — Portal de Calificaciones

Plataforma: Portal de Calificaciones, Universidad Felipe Villanueva.

Idioma: español neutro. Los tres guiones son exclusivamente de guion; no implica grabación.

Convenciones:

- Los subtítulos sugeridos tienen 60 caracteres o menos, incluidos espacios.
- Los datos de alumnos, grupos y notas son ficticios de ejemplo; se deben sustituir por datos reales de la sede de grabación antes de grabar.
- Los marcadores `[CORREO_*]`, `[CONTRASEÑA_*]` y `[ALUMNO]` indican credenciales y registros que no deben aparecer en pantalla con datos reales.
- Las acciones de UI se nombran con las etiquetas exactas que muestra la interfaz.

---

## Video 1 — Admin: cargar calificaciones de un alumno

**Duración estimada:** 4 min 30 s

**Objetivo:** que un administrador seleccione un alumno, cargue asistencia, prácticas, extras y nota final, y guarde los cambios.

### Pasos

| # | Subtítulo sugerido | Acción exacta en UI |
|---|--------------------|---------------------|
| 1 | «Ingresa al portal con tu cuenta de administrador» | Abre la URL del portal en la pantalla de acceso: logotipo, título «Portal de Calificaciones» y subtítulo «Universidad Felipe Villanueva». |
| 2 | «Escribe tu correo y contraseña, luego Iniciar Sesión» | En el campo «Correo electrónico» escribe `[CORREO_ADMIN]`. En «Contraseña» escribe `[CONTRASEÑA_ADMIN]`; el botón ocular permite mostrarla. Haz clic en «Iniciar Sesión». La redirección lleva a `/admin`. |
| 3 | «En el menú lateral, abre Calificaciones» | En la barra lateral, haz clic en «Calificaciones» (ruta `/admin/calificaciones`). Verifica el encabezado «Calificaciones» y el texto «Gestionar calificaciones de alumnos». |
| 4 | «Escribe el nombre o número de control del alumno» | Haz clic en el buscador «Buscar por nombre o número de control...» y escribe el nombre o el número de control de `[ALUMNO]`. La búsqueda se dispara al dejar de escribir unos 300 ms. |
| 5 | «Selecciona al alumno de la lista de sugerencias» | En la lista desplegable de sugerencias, verifica nombre y número de control. Haz clic en la sugerencia correcta; también se puede bajar con «Arrow Down» y confirmar con «Enter». El botón «X» limpia la búsqueda. |
| 6 | «Revisa la tabla: una fila por materia de su carrera» | Observa la cabecera del alumno: nombre, carrera y el contador «N materias (X con calificación, Y pendientes)». Espera a que termine el esqueleto de carga. |
| 7 | «Marca las casillas de asistencia A1 a A5» | En la fila de la materia de ejemplo, marca las casillas en las columnas «A1», «A2», «A3», «A4» y «A5» según corresponda. Una casilla marcada equivale a asistencia 1; sin marcar, 0. |
| 8 | «Carga las prácticas y los extras en escala 0 a 10» | Escribe los valores en los campos numéricos «Prác. 1», «Prác. 2», «Extra 1» y «Extra 2». Cada campo acepta de 0 a 10; el backend recorta los valores fuera de ese rango. |
| 9 | «Escribe la calificación final de cada materia» | Escribe la nota en la columna «Final» (campo numérico 0-10, en negrita). En las filas nuevas, el texto «Sin calificar» se sustituye por el campo al cargar un valor. |
| 10 | «Las filas en ámbar son materias pendientes» | Señala la etiqueta «nueva» y el fondo ámbar de una fila sin nota previa. En la leyenda, comenta «Sin calificar», «Aprobado (≥8)», «Reprobado (<8)» y «Pendiente (N)». |
| 11 | «Haz clic en Guardar Cambios para aplicar todo» | Haz clic en el botón «Guardar Cambios» a la derecha de la cabecera del alumno. El botón muestra estado de carga: se recorren todas las filas, actualizando las existentes y creando las nuevas. |
| 12 | «Confirma el aviso: calificaciones guardadas» | Espera el aviso «N calificaciones guardadas exitosamente». Si hay fallos parciales, el aviso indica «N guardadas, M con error». Tras guardar, la tabla se recarga con los identificadores de las filas nuevas. |

### Reglas que se deben respetar en la grabación

- Las notas van en escala 0-10. El backend limita asistencias a 0 o 1 y el resto de campos a 0-10.
- La materia debe pertenecer a la carrera del alumno; si no, el guardado devuelve un error de carrera.
- Cada escritura genera un registro de auditoría en el servidor; no hace falta mostrarlo en pantalla.
- El periodo de la nota se hereda de la asignación vinculada al grupo del alumno.

---

## Video 2 — Profesor: editar calificaciones de su grupo

**Duración estimada:** 4 min 00 s

**Objetivo:** que un profesor seleccione una de sus asignaciones, edite la nota de un alumno de su grupo y confirme el guardado por fila.

### Pasos

| # | Subtítulo sugerido | Acción exacta en UI |
|---|--------------------|---------------------|
| 1 | «Ingresa como profesor al portal de calificaciones» | Abre la pantalla de acceso del portal con el logotipo y el título «Portal de Calificaciones». |
| 2 | «Escribe tus credenciales y pulsa Iniciar Sesión» | Escribe `[CORREO_PROFESOR]` en «Correo electrónico» y `[CONTRASEÑA_PROFESOR]` en «Contraseña». Haz clic en «Iniciar Sesión»; la redirección lleva a `/profesor`. |
| 3 | «Abre Calificaciones en el menú del profesor» | En la barra lateral, haz clic en «Calificaciones» (ruta `/profesor/calificaciones`). Verifica «Gestiona las calificaciones de tus alumnos». |
| 4 | «Selecciona materia y grupo en el desplegable» | Espera a que cargue el selector «Seleccionar Materia y Grupo». Haz clic y elige una opción con el formato «Materia - Grupo X (Carrera)». |
| 5 | «Verifica el badge: período activo para editar» | En la cabecera de la tabla, revisa el nombre de la materia, «Grupo X • Carrera» y el badge verde «✓ Período activo - puede editar». Si aparece «✗ Período cerrado», el aviso rojo indica la fecha de fin y las celdas quedan de solo lectura. |
| 6 | «Localiza al alumno en la tabla del grupo» | Busca la fila del alumno de ejemplo; la columna «Alumno» muestra nombre y número de control y permanece fija al desplazarse horizontalmente. |
| 7 | «Marca asistencia y ajusta P1, P2, Ext1 y Ext2» | Marca o desmarca las casillas «A1» a «A5». Escribe valores en «P1», «P2», «Ext1» y «Ext2»: campos numéricos de 0 a 10, con un decimal permitido. |
| 8 | «Modifica la nota final con un decimal, si aplica» | Escribe el valor en la columna «Final». Muestra un cambio con decimal, por ejemplo 8.5; el color del campo cambia según el valor. |
| 9 | «Aparece el icono Guardar al cambiar la fila» | Señala el botón con icono de guardar que aparece en la última columna de esa fila solo después de modificar un campo. |
| 10 | «Pulsa Guardar y espera el estado Guardando» | Haz clic en el icono de guardar de esa fila. Observa el indicador «Guardando...» con el icono giratorio. |
| 11 | «Confirma el check Guardado antes de seguir» | Espera el estado «Guardado» con icono de verificación; permanece cerca de 2 segundos y luego la fila se recarga con los datos persistidos. |
| 12 | «Si el período está cerrado, solo podrás consultar» | Muestra brevemente una asignación con badge «✗ Período cerrado»: las casillas se ven como ✓ o ✗ y las notas como texto, sin campos editables. |

### Reglas que se deben respetar en la grabación

- Solo se puede editar cuando el periodo de la asignación está activo; el backend rechaza la escritura con «El período de edición ha terminado».
- Un mismo profesor solo ve y modifica sus propias asignaciones.
- El guardado es por alumno y por fila; no hay botón global de guardado en esta pantalla.
- Los valores se limitan a 0-10 y cada modificación queda registrada en la auditoría del servidor.

---

## Video 3 — Alumno: consultar mis calificaciones

**Duración estimada:** 3 min 30 s

**Objetivo:** que un alumno acceda a su panel, interprete el promedio, recorra su historial por materia y entienda qué nota efectiva se muestra.

### Pasos

| # | Subtítulo sugerido | Acción exacta en UI |
|---|--------------------|---------------------|
| 1 | «Ingresa como alumno al portal de calificaciones» | Abre la pantalla de acceso del Portal de Calificaciones, Universidad Felipe Villanueva. |
| 2 | «Escribe tu correo y contraseña y entra al portal» | Escribe `[CORREO_ALUMNO]` en «Correo electrónico» y `[CONTRASEÑA_ALUMNO]` en «Contraseña». Haz clic en «Iniciar Sesión»; la redirección lleva a `/alumno`. |
| 3 | «Cierra el tour si aparece al primer ingreso» | Si aparece el tour de bienvenida, haz clic en «Cerrar tour» (o en «Siguiente» hasta terminar). El primer paso se titula «Tus calificaciones». |
| 4 | «En el Inicio, revisa tu promedio general» | En el panel «¡Bienvenido!», observa el número de control y la tarjeta «Promedio General». Si no hay notas, el valor es «-». |
| 5 | «Abre Mis Calificaciones desde el menú o el Inicio» | Haz clic en la tarjeta «Mis Calificaciones» («Consulta tu historial académico completo») o en «Calificaciones» de la barra lateral. Ruta: `/alumno/calificaciones`. |
| 6 | «Lee el encabezado: escala 0 a 10, mínimo 8» | Detente en el título «Mis Calificaciones» y el subtítulo «Historial académico - Escala 0-10 (mínimo 8 para aprobar)». |
| 7 | «Revisa las tarjetas: materias, promedio y aprobadas» | Señala las tres tarjetas: «Total Materias», «Promedio» y «Aprobadas». El promedio usa solo notas efectivas mayores que 0; si no hay ninguna, muestra «-». |
| 8 | «El Mapa Curricular muestra tu avance por color» | Muestra la tarjeta «Mapa Curricular» con «N materias · 9 cuatrimestres». Explica los estados: aprobado, reprobado, cursando y pendiente. |
| 9 | «En Detalle por Materia, consulta asistencias» | Desplázate a la tabla «Detalle por Materia». En «A1» a «A5», el símbolo ✓ indica asistencia y ✗ indica falta; «P1» y «P2» muestran las prácticas. |
| 10 | «La nota efectiva prioriza Extra 2, luego Extra 1» | En la columna «Calif. Final», explica el orden: Extraordinario 2, después Extraordinario 1 y, si no hay extras, la nota ordinaria. |
| 11 | «El rótulo entre paréntesis indica la fuente» | Señala el texto pequeño entre paréntesis junto a la nota: «Extraordinario 2», «Extraordinario 1» u «Ordinaria». |
| 12 | «El badge Estado resume aprobado o reprobado» | Muestra la columna «Estado» con los badges «Aprobado» (nota efectiva ≥ 8), «Reprobado» (< 8) o «Sin calificar». Cierra con la fila donde cambió el origen de la nota. |

### Reglas que se deben respetar en la grabación

- El promedio de la pantalla incluye únicamente calificaciones efectivas mayores que 0 y se muestra con un decimal.
- El contador «Aprobadas» aplica la misma prioridad de extras que la nota efectiva.
- El alumno solo puede consultar sus propias calificaciones; el backend rechaza el acceso a las de otro alumno.
- La tabla «Detalle por Materia» es la vista del historial en esta pantalla; no existe una pestaña adicional de historial.

---

## Notas de grabación

- **Resolución:** 1280x720 (16:9), a 30 fps. Mantener el zoom del navegador al 100 % para que las tablas anchas se vean completas.
- **Overlays de cursor:** mostrar el cursor del ratón con realce circular suave y leve retardo al hacer clic; marcar visualmente los clics con un anillo breve. El cursor debe desaparecer durante las pausas largas de carga.
- **Subtítulos:** ubicarlos en la parte inferior, centrados, con caja semitransparente y texto blanco de 24 a 28 px. Respetar el límite de 60 caracteres por subtítulo. Sincronizar la entrada del subtítulo con el inicio de la acción correspondiente.
- **Pausas recomendadas:** tras el inicio de sesión (1 s), al abrir cada pantalla nueva (1,5 s), después de seleccionar alumno o grupo y cargar la tabla (2 s), antes de guardar (1,5 s) y al mostrar el aviso de confirmación (2 s). En el video 3, pausar 2 s en el Mapa Curricular y 2 s en la nota efectiva con su etiqueta de fuente.
- **Datos y privacidad:** usar cuentas y registros de demostración; difuminar correos reales, números de control reales y cualquier dato de otra sede. Los controles de sede del backend impiden ver alumnos de otra sede, pero eso no sustituye el cuidado en la edición.
- **Orden de edición:** grabar los tres videos con el mismo navegador y estado de sesión limpio; cerrar sesión entre videos para mostrar la pantalla de acceso completa.
