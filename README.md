# RadioLog

Registro de escuchas de radio (onda media, onda corta y FM) y directorio de frecuencias VHF/UHF.
Todo se guarda en un solo archivo SQLite, sin servidor ni cuenta. Hecho con Python, SQLite y Tkinter,
sin dependencias externas para el uso normal.

> A Python-based radio listening log in a local database (MW / SW / FM), with a VHF/UHF frequency
> directory, shortwave schedules (EiBi), reception reports and QSL tracking. The interface is in Spanish.

## Qué hace

- **Ingreso de escuchas** MW / SW / FM, con hora local o UTC (convierte entre ambas), banda de metros
  automática, SINPO, receptor, antena e índices solares.
- **Avisos al guardar**: si ya tenías esa estación en esa frecuencia (↺) y si es una estación o un país nuevo (★).
- **Historial** con filtros (texto, banda, país, idioma, fechas, frecuencia, QSL, novedad), orden por columna
  y exportación a CSV.
- **Directorio de frecuencias VHF/UHF** con servicio, tono, modo y parámetros propios de cada modo digital
  (por ejemplo TG, CC y slot en DMR), definibles para cualquier modo.
- **Horarios de emisoras** a partir del CSV de [EiBi](http://www.eibispace.de): qué está al aire a una hora
  UTC dada, con país e idioma por nombre.
- **Informes de recepción** en español e inglés, listos para copiar y enviar a la emisora, y **seguimiento de QSL**.
- **Estadísticas** en texto: por banda, mes, hora UTC, países y estaciones más escuchados.
- **Exportación a CHIRP** de las frecuencias FM, NFM y AM del directorio.
- **Catálogos** editables para todos los desplegables, y guía de uso dentro del programa (tecla F1).

## Requisitos

- Python 3.8 o superior.
- Tkinter:
  - **Windows**: viene con Python.
  - **Arch / EndeavourOS**: `sudo pacman -S tk`
  - **Debian / Ubuntu**: `sudo apt install python3-tk`
- Opcional: `pip install openpyxl`, solo para importar archivos `.xlsx` (los `.ods` no lo necesitan).

## Cómo usarlo

```
git clone <url-del-repositorio>
cd RadioLog
python3 radiolog.pyw        # Linux
```

En Windows basta con hacer doble clic en `radiolog.pyw` (no abre consola). La primera vez se crea
`radiolog.db` junto al lanzador.

Si algo falla al iniciar o dentro del programa, el error se muestra en una ventana y queda en
`radiolog_error.log`.

## Estructura

```
radiolog.pyw          lanzador (lo único que se abre)
radiolog.db           tu base de datos (se crea sola; no se sube a Git)
respaldos/            copias de seguridad (tampoco se suben)
app/
  __init__.py         nombre y versión
  nucleo.py           constantes, validaciones y base de datos (sin tkinter)
  radiolog.py         la interfaz
  herramientas.py     horarios EiBi, informes, exportaciones y estadísticas (sin tkinter)
  importador.py       importación por terminal desde Excel / ODS (opcional)
  ayuda.py            texto de la guía de uso
```

`nucleo.py` y `herramientas.py` no usan interfaz gráfica, así que se pueden probar desde la terminal.

## Tus datos

- Todo vive en `radiolog.db`. Para llevar tu registro a otro equipo, copia ese archivo.
- **Archivo > Respaldar base de datos…** crea una copia con fecha en `respaldos/`. Para restaurarla,
  cierra RadioLog y reemplaza `radiolog.db` por la copia.
- `radiolog.db` y `respaldos/` están en `.gitignore`: tu registro no se sube al repositorio.

## Horarios de emisoras (EiBi)

RadioLog no descarga nada por su cuenta.

1. Baja el CSV de la temporada desde [www.eibispace.de](http://www.eibispace.de) (por ejemplo `sked-b26.csv`).
2. En la página **Horarios**, pulsa «Importar CSV de EiBi…».
3. Cada temporada, importa el archivo nuevo: reemplaza al anterior.

Todas las horas son UTC.

## Importar una planilla (herramienta de terminal)

RadioLog no ofrece importación en la ventana: un usuario nuevo empieza con la base vacía. El módulo
`app/importador.py` se escribió para traspasar un libro con un formato fijo y queda como herramienta
de terminal. Espera hojas llamadas `LOG MW`, `LOG SW BC`, `LOG SW HAM` y `LOG FM BC`, con los
encabezados en la primera fila (Fecha, Hora local, Frec kHz o MHz, Estación, País, Idioma, SINPO…).
Desde la carpeta principal:

```
python3 -m app.importador RadioLog_2026.ods             # solo vista previa
python3 -m app.importador RadioLog_2026.ods --aplicar   # importa de verdad (con respaldo previo)
```

En Windows, usa `python` en vez de `python3`. Se puede importar la misma planilla varias veces: lo que
ya existe se omite.

## Créditos

- Horarios de emisoras: [EiBi](http://www.eibispace.de).
- Memorias de equipo: formato CSV de [CHIRP](https://chirpmyradio.com).