# -*- coding: utf-8 -*-
"""
Texto de la guía de RadioLog (menú Ayuda > Guía de uso, o la tecla F1).

Para editarla basta con cambiar los textos de abajo. Formato de cada sección:
  "## Subtítulo"   línea de subtítulo
  "• texto"        elemento de lista
  cualquier otra línea es un párrafo normal.
"""

SECCIONES = [
    ("Primeros pasos", """
RadioLog guarda tus escuchas de radio (onda media, onda corta y FM) y un directorio de frecuencias VHF/UHF. Todo queda en un solo archivo, radiolog.db, junto al lanzador.

## La barra lateral
• Inicio: resumen con tus totales y accesos rápidos.
• Ingreso: el formulario para anotar una escucha nueva; debajo, las últimas escuchas.
• Escuchas: el historial completo, con filtros, orden y exportación.
• Frecuencias: tu directorio VHF/UHF (servicios, tonos, modos digitales).
• Horarios: qué emisoras de onda corta y media están al aire, según EiBi.
• Estadísticas: un resumen de lo que has escuchado.
• Catálogos: administración de las listas desplegables.

## Un día normal
1. Entra a Ingreso, escribe la frecuencia y la estación, y pulsa Guardar (o Ctrl+S).
2. Revisa el aviso de color ámbar que aparece al guardar: te dice si ya tenías esa estación o si es nueva.
3. Más tarde, en Escuchas, filtra, ordena o exporta lo registrado.

## Dónde están tus datos
• radiolog.db: la base de datos. Cópiala para llevar tu registro a otro equipo.
• respaldos/: copias de seguridad: las que creas con Archivo > Respaldar base de datos y una automática semanal que se crea al cerrar el programa.
• radiolog_error.log: solo aparece si el programa tuvo un error inesperado.
"""),

    ("Ingreso de escuchas", """
## Hora local o UTC
El campo Zona indica en qué hora escribes: Local (la del sistema) o UTC. A la derecha de los botones ves siempre la conversión a la otra hora. El botón Ahora pone la fecha y hora actuales en la zona elegida. Si no anotaste la hora, se guarda solo la fecha.

## Banda y frecuencia
• MW y SW se escriben en kHz; FM, en MHz.
• Al elegir la banda se proponen el modo y el tipo habituales.
• En onda corta, la banda de metros (49m, 31m…) se calcula sola.
• Al salir del campo Frecuencia, si ya habías escuchado esa frecuencia, se completan estación, país, idioma y sitio de transmisión con lo último que anotaste (solo en los campos vacíos).

## Calidad de señal
SINPO de 5 dígitos (por ejemplo 45434) o SIO de 3 dígitos. En FM el campo se usa para RDS; en MW y SW, para la QSL.

## Informe y QSL
Las fechas «Informe enviado» y «QSL recibida» sirven para el seguimiento de QSL. Al elegir QSL = Sí, la fecha de recepción se completa con la de hoy.

## Campos que se conservan
Al guardar se conservan Zona, Fecha, Banda, Modo, Tipo, Radio y Antena, para anotar varias escuchas seguidas sin repetirlos. Limpiar vacía el formulario.

## Avisos al guardar
• ↺ Ya la tenías en esta frecuencia: cuántas veces y cuándo fue la última.
• ★ Estación nueva o País nuevo: es la primera vez que los registras.

## Editar y borrar
Doble clic en una fila de la tabla de abajo (las últimas 15) para cargarla y editarla. «Eliminar seleccionado» borra la fila marcada.

## Sugerencias
Estación, País y Sitio TX ofrecen los valores que ya usaste: escribe y abre la lista desplegable para ver solo los que coinciden.
"""),

    ("Historial de escuchas", """
La pestaña Escuchas muestra todo lo registrado.

## Filtros
• Buscar: texto en cualquier columna (sin distinguir tildes ni mayúsculas).
• Banda, País e Idioma.
• Desde / Hasta: fechas UTC con formato AAAA-MM-DD.
• Frecuencia: hasta 110 se entiende como MHz (FM); desde ahí, como kHz.
• QSL: sin informe enviado, informe enviado sin respuesta o QSL recibida.
• Novedad: solo las primeras escuchas de cada país o de cada estación.

## Ordenar
Clic en el encabezado de una columna para ordenar; otro clic invierte el orden. La frecuencia se ordena por su valor numérico.

## Acciones
• Editar (o doble clic): la abre en Ingreso.
• Eliminar: acepta varias filas seleccionadas (también con la tecla Supr).
• Informe de recepción…: genera el texto para enviar a la emisora.
• Marcar informe enviado / Marcar QSL recibida: registra la fecha de hoy en las filas seleccionadas.
• Misma frecuencia: filtra todo lo que has escuchado en la frecuencia de la fila seleccionada.
• Exportar CSV…: guarda lo que ves en la tabla.

## La columna Novedad
★ País, ★ Estación o ★ País y estación marcan la primera vez que registraste cada uno. «Rumanía» y «Rumania» cuentan como lo mismo; «EEUU» y «USA», no. Las escuchas sin fecha se consideran las más recientes, así que no le quitan la marca a las que sí tienen fecha.
"""),

    ("Frecuencias y modos digitales", """
El directorio guarda frecuencias VHF/UHF con su modo, tono, servicio, institución y ciudad. En la tabla puedes ordenar por cualquier columna, buscar y filtrar por servicio.

## Parámetros según el modo
Los modos digitales necesitan datos propios: en DMR, por ejemplo, el TG, el CC y el slot. Debajo del formulario hay una fila llamada «Parámetros del modo». Sus cuadros aparecen y desaparecen según el modo que elijas, y se guardan junto a la frecuencia.

¿Qué cuadros aparecen? Los define el catálogo de modos, no el programa. Por eso funciona con cualquier modo nuevo:
1. Abre Catálogos > Modos VHF (o el botón «…» junto al campo Modo).
2. Pulsa Agregar y escribe el nombre del modo nuevo (por ejemplo TETRA).
3. El programa te pregunta cuáles son sus parámetros. Escríbelos separados por coma: MCC, MNC, TG.
4. Listo: al elegir ese modo en el formulario aparecen esos tres cuadros.

Para cambiar los parámetros de un modo existente: Catálogos > Modos VHF, selecciona el modo y pulsa «Parámetros…». Vienen de fábrica DMR (TG, CC, Slot) y P25 (NAC, TG); los demás modos no tienen cuadros extra.

Si un registro tiene un parámetro que el modo ya no define, se sigue mostrando para no perder el dato. Al cambiar de un modo a otro, los cuadros con el mismo nombre conservan lo escrito.

## Verificación
Marca «Verificada = Sí» cuando hayas confirmado la frecuencia; la fecha se completa sola.

## Exportar a CHIRP
El botón «Exportar a CHIRP…» guarda en CSV lo que ves en la tabla (respeta filtro, búsqueda y orden). Solo se exportan FM, NFM y AM: los modos digitales se omiten. Fuera de los radioaficionados se marca Duplex «off» para que el equipo no transmita en esa frecuencia. Revisa el diálogo de importación de CHIRP la primera vez.
"""),

    ("Catálogos y listas desplegables", """
Los desplegables (modo, idioma, receptor, antena, servicio…) se alimentan de catálogos que tú administras.

## El botón «…»
Junto a cada desplegable con catálogo hay un botón «…». Abre el administrador directamente en esa lista, donde puedes agregar, renombrar y eliminar. También está en la barra lateral (Catálogos) y en el menú Datos.

## Renombrar
Al renombrar un elemento, el programa te pregunta si quieres actualizar también los registros que lo usaban. Si respondes que no, quedan con el nombre anterior.

## Eliminar
Eliminar un elemento solo lo quita de la lista; no modifica registros anteriores. El aviso te dice cuántos registros lo usan.

## Valores nuevos
Si escribes a mano un valor nuevo en un desplegable y guardas, pasa a formar parte de su catálogo.

## Listas fijas
Banda, Zona, RDS/QSL y Verificada no son catálogos: el programa depende de sus valores.
"""),

    ("Horarios de emisoras (EiBi)", """
La página Horarios consulta los horarios de radiodifusión en onda corta y media de EiBi (www.eibispace.de). También acepta el CSV de swskeds (el formato se reconoce solo). La app no descarga nada sola: tú bajas el archivo y lo importas.

## Cómo cargarlos
1. En www.eibispace.de baja el CSV de la temporada (por ejemplo sked-b26.csv).
2. En Horarios (o Datos > Importar horarios de EiBi…) pulsa «Importar CSV de EiBi…».
3. Cada temporada, importa el archivo nuevo: reemplaza al anterior.

## Buscar
• Frecuencia en kHz con una tolerancia (±).
• «Solo al aire a las» una hora UTC; el botón Ahora pone la hora actual.
• Texto: estación, idioma, país u objetivo. El país y el idioma se pueden escribir con su nombre («Chile», «español») o con el código de EiBi («CHL», «S»).
• Los encabezados ordenan la tabla. El orden vale para todos los resultados; la tabla muestra los primeros 1000.

## Desde el Ingreso
El botón «Horarios…» del formulario abre esta página con la frecuencia y la hora UTC que estás anotando. Con «Usar en Ingreso» (o doble clic) la estación elegida vuelve al formulario con su frecuencia.

## Límites
• Todas las horas son UTC.
• Los días indicados con letras (Mo-Fr, Sa…) se respetan; los escritos con números, no se usan para filtrar.
• Las fechas de inicio y término de cada línea no se usan.
• Los códigos de país e idioma que el programa reconoce se muestran con su nombre; los demás, tal como vienen en el archivo.
• Para emisiones que cruzan la medianoche, el día indicado se toma como el de inicio.
"""),

    ("Informes de recepción y QSL", """
## Mis datos
En Datos > Mis datos para informes escribe tu nombre, indicativo, ubicación y correo. Se usan en la firma de cada informe; lo que falte aparece entre [corchetes].

## Generar el informe
En Escuchas, selecciona una fila y pulsa «Informe de recepción…». Elige español o inglés. El texto incluye estación, frecuencia, fecha y hora UTC, idioma, SINPO desglosado, receptor, antena y tus notas. Puedes editarlo antes de copiarlo o guardarlo como .txt.

## Seguimiento
• «Marcar como enviado» (en el informe) o «Marcar informe enviado» (en el historial) anotan la fecha de hoy.
• «Marcar QSL recibida» registra la llegada de la tarjeta.
• El Inicio muestra cuántos informes siguen sin respuesta, y el filtro QSL del historial los lista.
"""),

    ("Exportar y respaldar", """
## Importar una planilla (solo por terminal)
RadioLog ya no ofrece la importación en la ventana: sirvió para traspasar un libro con un formato fijo (hojas LOG MW, LOG SW BC, LOG SW HAM y LOG FM BC). Si tienes ese formato, desde la carpeta principal: python3 -m app.importador archivo.ods muestra una vista previa, y con --aplicar importa de verdad (se crea un respaldo antes). Los .xlsx necesitan la biblioteca openpyxl (pip install openpyxl); los .ods no.

## Exportar
• Escuchas > Exportar CSV…: lo que ves en la tabla.
• Archivo > Exportar todas las escuchas a CSV…: todo el registro.
• Los CSV usan «;» como separador, coma decimal y UTF-8: se abren bien con doble clic en Excel o LibreOffice en español.
• Los textos que empiezan con =, +, - o @ llevan un apóstrofo delante para que Excel no los trate como fórmulas.

## Importar escuchas desde un CSV
Archivo > Importar escuchas desde CSV… lee un archivo con el mismo formato que se exporta. Primero muestra una vista previa (cuántas filas son nuevas, cuántas ya existían y cuáles tienen errores) y solo guarda si pulsas «Importar ahora». Antes de guardar se crea un respaldo de la base, y todo se aplica junto o no se aplica nada.
• Una escucha se considera repetida si ya existe otra con la misma fecha y hora UTC, banda, frecuencia y estación; esas filas se omiten. Importar dos veces el mismo archivo no duplica nada.
• Las filas con errores se omiten, con su número de fila (la 1 es el encabezado) y el motivo; las demás se importan.
• Las radios, antenas, idiomas, tipos y modos nuevos que aparezcan se agregan a los catálogos.

## Formato del CSV
La primera fila es el encabezado y cada fila siguiente es una escucha. Solo «banda» y «frecuencia» son obligatorias; las demás columnas son opcionales y pueden ir en cualquier orden. Al exportar, el archivo usa «;» y coma decimal; al importar también se aceptan «,» y tabulador, y punto o coma decimal.
• fecha_utc, hora_utc: AAAA-MM-DD y HH:MM. También se aceptan DD/MM/AAAA (con el día primero) y HHMM.
• fecha_local, hora_local: igual. Si falta la UTC se calcula desde la local, y al revés.
• banda: MW, SW o FM.
• frecuencia: número; kHz en MW y SW, MHz en FM. Si el archivo trae la columna «unidad» (kHz o MHz), se respeta.
• banda_m: 49m, 31m… (solo SW; si falta, se calcula).
• estacion, pais, idioma, sitio_tx, tipo, modo, radio, antena, notas: texto libre.
• sinpo: 5 dígitos del 1 al 5 (por ejemplo 45434), o 3 (SIO).
• sfi, k, a: números (k de 0 a 9).
• rds (solo FM) y qsl (MW y SW): Sí o No.
• informe_enviado, qsl_fecha: fechas.
Las columnas que no son del estándar se ignoran. Lo más simple para partir es exportar un archivo desde RadioLog y usarlo como modelo.

## Respaldar
Archivo > Respaldar base de datos… crea una copia con fecha en la carpeta respaldos/. Para restaurar, cierra RadioLog y reemplaza radiolog.db por la copia. Además, al cerrar RadioLog se crea solo un respaldo automático (como máximo uno por semana; se conservan los 10 últimos, con el prefijo radiolog_auto_ en la carpeta respaldos/).
"""),

    ("Estadísticas", """
Resumen en texto con barras: escuchas por banda, por banda de metros, por mes (últimos 12), por hora UTC, países y estaciones más escuchados, países distintos por banda y seguimiento de QSL. El botón Actualizar vuelve a calcularlo y Copiar lo lleva al portapapeles.
"""),

    ("Atajos y trucos", """
• Ctrl+S: guarda el formulario de la pestaña actual (Ingreso o Frecuencias).
• F1: abre esta guía.
• Doble clic en una fila: editar (Ingreso, Frecuencias y Escuchas) o usar la línea (Horarios).
• Clic en un encabezado de tabla: ordenar; otro clic, invertir.
• Supr en el historial: eliminar las filas seleccionadas.
• Botón «…» junto a un desplegable: administrar su lista.
"""),

    ("Solución de problemas", """
## No abre en Linux
Falta tkinter. En Arch/EndeavourOS: sudo pacman -S tk.

## En Windows no pasa nada al abrir
El lanzador no tiene consola. Si hubo un error, se muestra en una ventana y queda en radiolog_error.log, junto al lanzador.

## Un botón no hace nada
Los errores dentro de la aplicación se muestran en una ventana y se guardan en radiolog_error.log. Si se repite, envía ese archivo.

## La hora local está mal
RadioLog usa la hora y la zona horaria del sistema operativo. Revísalas allí.

## Quiero empezar de cero
Cierra RadioLog, mueve radiolog.db a otra carpeta y vuelve a abrir: se crea una base vacía.
"""),

    ("Novedades por versión", """
## 1.6
• Archivo > Importar escuchas desde CSV…: lee el mismo formato que se exporta, con vista previa, respaldo previo y detección de repetidas. La guía describe el formato columna por columna.
• Exportar e importar son ahora una ida y vuelta sin pérdida: lo que exportas se puede volver a importar tal cual.

## 1.5
• La importación desde Excel / ODS ya no está en la ventana: un usuario nuevo empieza con la base vacía. El importador sigue disponible por terminal (python3 -m app.importador).
• Los catálogos iniciales (receptores, antenas y servicios VHF) son neutros; tus listas actuales no cambian.
• Respaldo automático al cerrar el programa (como máximo uno por semana; se conservan los 10 últimos).
• La base guarda la versión de su estructura: una base creada por una versión más nueva ya no se abre con una más antigua.

## 1.4
• Horarios: ahora también se importa el CSV de swskeds. El formato (EiBi o swskeds) se reconoce solo por el encabezado.
• En swskeds la frecuencia viene en Hz y se convierte a kHz; los días vienen como «.mtwtf.» y se muestran como Mo-Fr, Sa, etc.
• Horarios muestra sitio de transmisión, potencia (kW) y fuente (EiBi, Aoki, HFCC…) cuando el archivo los trae, y un filtro «Fuente» para ver una sola (el archivo fusionado repite emisiones que aparecen en varias fuentes).
• Los países e idiomas en inglés de swskeds se muestran en español y se pueden buscar con ambos nombres.
• La búsqueda por texto en Horarios es más rápida: el texto se prepara al importar (vuelve a importar tu CSV para aprovecharlo).

## 1.3.1
• La importación desde la terminal ahora sí funciona sin Tk instalado.
• El filtro «Hasta» del historial ya no incluye las escuchas sin fecha.
• Horarios: el día de la semana se calcula con la fecha UTC actual, no con la del arranque.

## 1.3
• La lógica y la base de datos pasaron a app/nucleo.py, sin tkinter: la importación desde la terminal ya no necesita Tk.
• Las frecuencias con decimales (por ejemplo 11765.25) ya no se acortan al mostrarlas ni al editarlas.
• Horarios: el país y el idioma se muestran con su nombre y se pueden buscar por nombre o por código; el orden por columna vale para todos los resultados.
• Las escuchas sin fecha ya no le quitan la marca ★ a las que sí tienen fecha.
• «Marcar QSL recibida» en FM solo anota la fecha, sin tocar el campo RDS.
• Los CSV protegen los textos que Excel podría tomar por fórmulas.
• Las estadísticas no fallan si ninguna escucha tiene fecha.

## 1.2
• Parámetros por modo digital en Frecuencias (TG, CC y slot en DMR), definibles para cualquier modo.
• Guía de uso y «Acerca de».
• El programa se organizó en la carpeta app/; los respaldos van a respaldos/.
• Los errores dentro de la aplicación se muestran y se guardan en radiolog_error.log.

## 1.1
• Ingreso y Escuchas separadas: formulario con las últimas 15 escuchas, e historial con filtros y orden.
• Orden por columna, filtros por fecha, país y frecuencia, aviso de repetidas y marcas de novedad.
• Seguimiento de QSL e informe de recepción en español e inglés.
• Horarios de emisoras (EiBi), estadísticas, exportación a CSV y a CHIRP, y respaldo desde el menú.
• Catálogos para todos los desplegables, con el botón «…».

## 1.0
• Versión base: ingreso de escuchas MW/SW/FM, directorio de frecuencias VHF, catálogos e importación desde Excel/ODS.
"""),
]
