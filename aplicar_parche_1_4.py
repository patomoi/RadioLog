#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parche RadioLog 1.3.1 -> 1.4: horarios de swskeds (además de EiBi)

Uso: copia este archivo a la carpeta principal (donde está radiolog.pyw) y ejecútalo:
    py aplicar_parche_1_4.py        (en Linux: python3 aplicar_parche_1_4.py)

Qué hace:
  - El botón «Importar CSV de horarios…» reconoce solo si el archivo es de EiBi o de swskeds.
  - swskeds: la frecuencia viene en Hz (se pasa a kHz), las horas sin ceros (441 = 04:41) y los
    días como «.mtwtf.» (se muestran como Mo-Fr). Se guardan además modo, sitio, potencia y fuente.
  - Países e idiomas en inglés se muestran y se buscan también en español.
  - La búsqueda por texto en Horarios es más rápida (el texto se prepara al importar).
  - Las bases antiguas se actualizan solas (columnas nuevas en la tabla de horarios).

Es seguro: primero comprueba que cada cambio encaja exactamente una vez; si algo no coincide,
no toca ningún archivo. Antes de escribir deja una copia .bak de cada archivo.
"""
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# ══════════════════════════════════════════════════════════════════════════
#  Texto nuevo para herramientas.py
# ══════════════════════════════════════════════════════════════════════════

H1_NUEVO = '''# Nombres en inglés (los usa swskeds) -> español. Los que no estén aquí se muestran tal cual.
_PAISES_EN = (
    ("Albania", "Albania"), ("Algeria", "Argelia"), ("Angola", "Angola"), ("Argentina", "Argentina"),
    ("Armenia", "Armenia"), ("Australia", "Australia"), ("Austria", "Austria"),
    ("Azerbaijan", "Azerbaiyán"), ("Bangladesh", "Bangladés"), ("Belarus", "Bielorrusia"),
    ("Belgium", "Bélgica"), ("Bolivia", "Bolivia"), ("Brazil", "Brasil"), ("Bulgaria", "Bulgaria"),
    ("Cambodia", "Camboya"), ("Cameroon", "Camerún"), ("Canada", "Canadá"), ("Chile", "Chile"),
    ("China", "China"), ("Colombia", "Colombia"), ("Costa Rica", "Costa Rica"),
    ("Croatia", "Croacia"), ("Cuba", "Cuba"), ("Cyprus", "Chipre"), ("Czech Rep.", "Chequia"),
    ("Czech Republic", "Chequia"), ("Czechia", "Chequia"), ("Denmark", "Dinamarca"),
    ("Dominican Rep.", "República Dominicana"), ("Ecuador", "Ecuador"), ("Egypt", "Egipto"),
    ("El Salvador", "El Salvador"), ("Estonia", "Estonia"), ("Ethiopia", "Etiopía"),
    ("Finland", "Finlandia"), ("France", "Francia"), ("Georgia", "Georgia"), ("Germany", "Alemania"),
    ("Ghana", "Ghana"), ("Greece", "Grecia"), ("Guatemala", "Guatemala"), ("Haiti", "Haití"),
    ("Honduras", "Honduras"), ("Hungary", "Hungría"), ("Iceland", "Islandia"), ("India", "India"),
    ("Indonesia", "Indonesia"), ("Iran", "Irán"), ("Iraq", "Irak"), ("Ireland", "Irlanda"),
    ("Israel", "Israel"), ("Italy", "Italia"), ("Japan", "Japón"), ("Jordan", "Jordania"),
    ("Kazakhstan", "Kazajistán"), ("Kenya", "Kenia"), ("Korea", "Corea del Sur"),
    ("S. Korea", "Corea del Sur"), ("South Korea", "Corea del Sur"),
    ("N. Korea", "Corea del Norte"), ("North Korea", "Corea del Norte"), ("Kuwait", "Kuwait"),
    ("Kyrgyzstan", "Kirguistán"), ("Laos", "Laos"), ("Latvia", "Letonia"), ("Lebanon", "Líbano"),
    ("Libya", "Libia"), ("Lithuania", "Lituania"), ("Luxembourg", "Luxemburgo"),
    ("Malaysia", "Malasia"), ("Malta", "Malta"), ("Mexico", "México"), ("Moldova", "Moldavia"),
    ("Mongolia", "Mongolia"), ("Morocco", "Marruecos"), ("Myanmar", "Myanmar"), ("Nepal", "Nepal"),
    ("Netherlands", "Países Bajos"), ("New Zealand", "Nueva Zelanda"), ("Nicaragua", "Nicaragua"),
    ("Nigeria", "Nigeria"), ("Norway", "Noruega"), ("Oman", "Omán"), ("Pakistan", "Pakistán"),
    ("Panama", "Panamá"), ("Paraguay", "Paraguay"), ("Peru", "Perú"), ("Philippines", "Filipinas"),
    ("Poland", "Polonia"), ("Portugal", "Portugal"), ("Qatar", "Catar"), ("Romania", "Rumanía"),
    ("Russia", "Rusia"), ("Russ.Fed.", "Rusia"), ("Russian Fed.", "Rusia"),
    ("Saudi Arabia", "Arabia Saudita"), ("Serbia", "Serbia"), ("Singapore", "Singapur"),
    ("Slovakia", "Eslovaquia"), ("Slovenia", "Eslovenia"), ("South Africa", "Sudáfrica"),
    ("Spain", "España"), ("Sri Lanka", "Sri Lanka"), ("Sudan", "Sudán"), ("Sweden", "Suecia"),
    ("Switzerland", "Suiza"), ("Syria", "Siria"), ("Taiwan", "Taiwán"), ("Tajikistan", "Tayikistán"),
    ("Thailand", "Tailandia"), ("Tunisia", "Túnez"), ("Turkey", "Turquía"),
    ("Turkmenistan", "Turkmenistán"), ("UAE", "Emiratos Árabes Unidos"),
    ("U.A.E.", "Emiratos Árabes Unidos"), ("UK", "Reino Unido"), ("United Kingdom", "Reino Unido"),
    ("Ukraine", "Ucrania"), ("Uruguay", "Uruguay"), ("USA", "Estados Unidos"),
    ("Uzbekistan", "Uzbekistán"), ("Vatican", "Vaticano"), ("Venezuela", "Venezuela"),
    ("Vietnam", "Vietnam"), ("Yemen", "Yemen"),
    ("Eswatini", "Esuatini"), ("Madagascar", "Madagascar"), ("Alaska", "Alaska"), ("Guam", "Guam"),
    ("Mali", "Malí"), ("Ascension Isl.", "Isla Ascensión"), ("Hawaii", "Hawái"), ("Benin", "Benín"),
    ("Vanuatu", "Vanuatu"), ("Bahrain", "Baréin"), ("Solomon Islands", "Islas Salomón"),
    ("Zambia", "Zambia"), ("Botswana", "Botsuana"), ("Trinidad and Tobago", "Trinidad y Tobago"),
    ("Bhutan", "Bután"), ("Moldava", "Moldavia"), ("Liberia", "Liberia"), ("Chad", "Chad"),
    ("Fiji", "Fiyi"), ("Somalia", "Somalia"), ("Senegal", "Senegal"), ("Congo", "Congo"),
    ("Lao P.D.R.", "Laos"), ("Maldives", "Maldivas"), ("Monaco", "Mónaco"), ("Uganda", "Uganda"),
    ("Côte d'Ivoire", "Costa de Marfil"), ("Guinea", "Guinea"), ("Seychelles", "Seychelles"),
    # códigos que swskeds deja sin convertir en algunas líneas
    ("HKG", "Hong Kong"), ("PLW", "Palaos"), ("AZR", "Azores"), ("PTR", "Puerto Rico"),
    ("BER", "Bermudas"), ("CYM", "Islas Caimán"), ("FRO", "Islas Feroe"), ("ATA", "Antártida"),
    ("CNR", "Islas Canarias"), ("TIB", "Tíbet"), ("CLA", "Clandestina"), ("MRT", "Martinica"),
)
PAISES_EN = {normalizar(k): v for k, v in _PAISES_EN}

_IDIOMAS_EN = (
    ("Albanian", "Albanés"), ("Amharic", "Amárico"), ("Arabic", "Árabe"), ("Aymara", "Aimara"),
    ("Belarusian", "Bielorruso"), ("Bengali", "Bengalí"), ("Bulgarian", "Búlgaro"),
    ("Chinese", "Chino"), ("Croatian", "Croata"), ("Czech", "Checo"), ("Danish", "Danés"),
    ("Dutch", "Neerlandés"), ("English", "Inglés"), ("Esperanto", "Esperanto"),
    ("Finnish", "Finés"), ("French", "Francés"), ("German", "Alemán"), ("Greek", "Griego"),
    ("Guarani", "Guaraní"), ("Hausa", "Hausa"), ("Hebrew", "Hebreo"), ("Hindi", "Hindi"),
    ("Hungarian", "Húngaro"), ("Icelandic", "Islandés"), ("Indonesian", "Indonesio"),
    ("Italian", "Italiano"), ("Japanese", "Japonés"), ("Korean", "Coreano"), ("Latin", "Latín"),
    ("Malay", "Malayo"), ("Mongolian", "Mongol"), ("Norwegian", "Noruego"),
    ("Persian", "Persa"), ("Polish", "Polaco"), ("Portuguese", "Portugués"),
    ("Quechua", "Quechua"), ("Romanian", "Rumano"), ("Russian", "Ruso"), ("Serbian", "Serbio"),
    ("Spanish", "Español"), ("Swahili", "Suajili"), ("Swedish", "Sueco"), ("Tagalog", "Tagalo"),
    ("Tamil", "Tamil"), ("Thai", "Tailandés"), ("Time Signal", "Señal horaria"),
    ("Turkish", "Turco"), ("Ukrainian", "Ucraniano"), ("Urdu", "Urdu"), ("Vietnamese", "Vietnamita"),
    ("Multilingual", "Multilingüe"), ("Tibetan", "Tibetano"), ("Pashto", "Pastún"),
    ("Farsi", "Farsi (persa)"), ("Cantonese", "Cantonés"), ("Mandarin", "Mandarín"),
    ("Dari", "Dari"), ("Somali", "Somalí"), ("Burmese", "Birmano"), ("Kazakh", "Kazajo"),
    ("Nepali", "Nepalí"), ("Khmer", "Jemer"), ("Lao", "Lao"), ("Malayalam", "Malayalam"),
    ("Oromo", "Oromo"), ("Filipino", "Filipino"), ("Uyghur", "Uigur"), ("Sinhala", "Cingalés"),
    ("Tigrinya", "Tigriña"), ("Kurdish", "Kurdo"), ("Azerbaijani", "Azerí"), ("Armenian", "Armenio"),
    ("Georgian", "Georgiano"), ("Uzbek", "Uzbeko"), ("Telugu", "Telugu"), ("Marathi", "Maratí"),
    ("Javanese", "Javanés"), ("Sundanese", "Sundanés"), ("Zulu", "Zulú"), ("Kashmiri", "Cachemiro"),
    ("Sanskrit", "Sánscrito"), ("Assamese", "Asamés"), ("Slovak", "Eslovaco"), ("Bosnian", "Bosnio"),
    ("Tajik", "Tayiko"), ("Turkmen", "Turcomano"), ("Kyrgyz", "Kirguís"), ("Chechen", "Checheno"),
    ("Tatar", "Tártaro"), ("Malagasy", "Malgache"), ("Time Signals", "Señales horarias"),
    ("Music", "Música"), ("Undetermined", "Indeterminado"),
)
IDIOMAS_EN = {normalizar(k): v for k, v in _IDIOMAS_EN}


def pais_itu(codigo):
'''

H2_NUEVO = '''    return PAISES_ITU.get(c.upper()) or PAISES_EN.get(normalizar(c), c)
'''

H3_NUEVO = '''    if c.upper() in IDIOMAS_EIBI:
        return IDIOMAS_EIBI[c.upper()]
    # varios juntos: nombres en inglés de swskeds ("French/Arabic/") o códigos de EiBi ("F,E")
    return "".join(IDIOMAS_EIBI.get(p.upper()) or IDIOMAS_EN.get(normalizar(p).strip(), p)
                   for p in re.split(r"([/,])", c))
'''

H4_NUEVO = '''        return datos.decode("utf-8-sig")
'''

H5_NUEVO = '''def _filas_eibi(texto):
    """Líneas de un CSV de EiBi -> (filas para la tabla horarios, cantidad descartada)."""
    filas, descartadas = [], 0
    for linea in texto.splitlines():
'''

H6_NUEVO = '''        campos += [""] * (11 - len(campos))
        filas.append((khz, inicio, fin) + tuple(c.strip() for c in campos[2:11])
                     + ("", "", "", "", "EiBi"))
    return filas, descartadas


# ── swskeds ────────────────────────────────────────────────────────────────
# CSV con coma como separador y encabezado:
#   Frequency,M,Station,On,Off,Language,Site,TX_Country,Days,Target,Notes,Pwr,Azi,
#   Org_Country,Source,Date
# La frecuencia viene en Hz, las horas sin ceros a la izquierda (441 = 04:41, 0 = 00:00)
# y los días como 7 letras que empiezan en domingo ("smtwtfs"; un punto = no transmite).

_LETRAS_SWSKEDS = "smtwtfs"


def _comprimir_dias(indices):
    """[0, 1, 2, 3, 4] -> 'Mo-Fr' ; [5, 6] -> 'Sa,Su' (lunes = 0)."""
    partes, i = [], 0
    while i < len(indices):
        j = i
        while j + 1 < len(indices) and indices[j + 1] == indices[j] + 1:
            j += 1
        if j - i >= 2:
            partes.append(f"{_DIAS[indices[i]]}-{_DIAS[indices[j]]}")
        else:
            partes += [_DIAS[k] for k in indices[i:j + 1]]
        i = j + 1
    return ",".join(partes)


def dias_swskeds(txt):
    """'.mtwtf.' -> 'Mo-Fr' ; 'smtwtfs' (todos los días) o algo ilegible -> ''."""
    t = (txt or "").strip().lower()
    if len(t) != 7 or any(c not in (".", esperada) for c, esperada in zip(t, _LETRAS_SWSKEDS)):
        return ""
    activos = sorted((i - 1) % 7 for i, c in enumerate(t) if c != ".")
    if len(activos) in (0, 7):
        return ""
    return _comprimir_dias(activos)


def _minutos_swskeds(txt):
    """'441' -> 281 (04:41) ; '0' -> 0 ; '2400' -> 1440."""
    if not txt.isdigit():
        raise ValueError(txt)
    horas, mins = divmod(int(txt), 100)
    if mins > 59 or horas > 24 or (horas == 24 and mins):
        raise ValueError(txt)
    return horas * 60 + mins


def _es_swskeds(texto):
    primera = next((linea for linea in texto.splitlines() if linea.strip()), "").lstrip("\\ufeff")
    return {"frequency", "on", "off", "station"} <= {c.strip().lower() for c in primera.split(",")}


def _filas_swskeds(texto):
    """CSV de swskeds -> (filas para la tabla horarios, cantidad descartada).
    Las columnas se buscan por nombre, así que el orden en el archivo no importa."""
    import io
    lector = csv.reader(io.StringIO(texto, newline=""))
    cols = {nombre.strip().lstrip("\\ufeff").lower(): i for i, nombre in enumerate(next(lector, []))}
    filas, descartadas = [], 0
    for campos in lector:
        if not any(c.strip() for c in campos):
            continue

        def g(nombre):
            i = cols.get(nombre)
            return campos[i].strip() if i is not None and i < len(campos) else ""

        try:
            khz = round(float(g("frequency").replace(",", ".")) / 1000, 3)
            inicio, fin = _minutos_swskeds(g("on")), _minutos_swskeds(g("off"))
        except ValueError:
            descartadas += 1
            continue
        filas.append((khz, inicio, fin, dias_swskeds(g("days")), g("tx_country"), g("station"),
                      g("language"), g("target"), g("notes"), "", "", "",
                      g("m"), g("site"), g("pwr"), g("azi"), g("source")))
    return filas, descartadas


def _texto_busqueda(r):
    """Texto sin tildes ni mayúsculas donde busca el cuadro de texto de Horarios.
    `r` puede ser una fila de la tabla o un dict con estas mismas claves."""
    return normalizar(f"{r['estacion']} {r['itu']} {pais_itu(r['itu'])} {r['idioma']} "
                      f"{idioma_eibi(r['idioma'])} {r['objetivo']} {r['notas']} {r['sitio'] or ''}")


def importar_horarios(con, ruta):
    """Reemplaza la tabla `horarios` con un CSV de EiBi o de swskeds (se reconoce solo).
    Devuelve (líneas importadas, líneas descartadas)."""
    texto = _leer_texto(ruta)
    if _es_swskeds(texto):
        formato, (filas, descartadas) = "swskeds", _filas_swskeds(texto)
    else:
        formato, (filas, descartadas) = "EiBi", _filas_eibi(texto)
    if not filas:
        raise ValueError("El archivo no parece un CSV de EiBi ni de swskeds: "
                         "no encontré líneas de horarios.")
    filas = [f + (_texto_busqueda({"estacion": f[5], "itu": f[4], "idioma": f[6], "objetivo": f[7],
                                   "notas": f[8], "sitio": f[13]}),) for f in filas]
    with con:
        con.execute("DELETE FROM horarios")
        con.executemany(
            "INSERT INTO horarios (khz, inicio, fin, dias, itu, estacion, idioma, objetivo, "
            "notas, persist, desde, hasta, modo, sitio, potencia, azimut, fuente, buscar) "
            "VALUES (" + ",".join("?" * 18) + ")", filas)
        con.execute("INSERT OR REPLACE INTO config (clave, valor) VALUES ('horarios_origen', ?)",
                    (f"{Path(ruta).name} · {formato} · importado el {datetime.now():%Y-%m-%d}",))
    return len(filas), descartadas


importar_eibi = importar_horarios      # nombre anterior, por si algo lo sigue usando
'''

H7_VIEJO = '''        if texto and texto not in normalizar(
                f"{r['estacion']} {r['itu']} {pais_itu(r['itu'])} {r['idioma']} "
                f"{idioma_eibi(r['idioma'])} {r['objetivo']} {r['notas']}"):
            continue
'''

H7_NUEVO = '''        if texto and texto not in (r["buscar"] or _texto_busqueda(r)):
            continue
'''

H5_VIEJO = '''def importar_eibi(con, ruta):
    """Reemplaza la tabla `horarios` con el contenido del CSV de EiBi.
    Devuelve (líneas importadas, líneas descartadas)."""
    filas, descartadas = [], 0
    for linea in _leer_texto(ruta).splitlines():
'''

H6_VIEJO = '''        campos += [""] * (11 - len(campos))
        filas.append((khz, inicio, fin) + tuple(c.strip() for c in campos[2:11]))
    if not filas:
        raise ValueError("El archivo no parece un CSV de EiBi: no encontré líneas de horarios.")
    with con:
        con.execute("DELETE FROM horarios")
        con.executemany(
            "INSERT INTO horarios (khz, inicio, fin, dias, itu, estacion, idioma, objetivo, "
            "notas, persist, desde, hasta) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", filas)
        con.execute("INSERT OR REPLACE INTO config (clave, valor) VALUES ('horarios_origen', ?)",
                    (f"{Path(ruta).name} · importado el {datetime.now():%Y-%m-%d}",))
    return len(filas), descartadas
'''

# ══════════════════════════════════════════════════════════════════════════

CAMBIOS = {
    "app/nucleo.py": [
        ('    notas    TEXT, persist TEXT, desde TEXT, hasta TEXT\n);\n',
         '    notas    TEXT, persist TEXT, desde TEXT, hasta TEXT,\n'
         '    modo TEXT, sitio TEXT, potencia TEXT, azimut TEXT, fuente TEXT,\n'
         '    buscar   TEXT      -- texto ya normalizado, para buscar rápido\n);\n'),
        ('                self.con.execute(f"ALTER TABLE {tabla} ADD COLUMN parametros TEXT")\n',
         '                self.con.execute(f"ALTER TABLE {tabla} ADD COLUMN parametros TEXT")\n'
         '        columnas = {r[1] for r in self.con.execute("PRAGMA table_info(horarios)")}\n'
         '        for nueva in ("modo", "sitio", "potencia", "azimut", "fuente", "buscar"):\n'
         '            if nueva not in columnas:\n'
         '                self.con.execute(f"ALTER TABLE horarios ADD COLUMN {nueva} TEXT")\n'),
    ],
    "app/herramientas.py": [
        ('def pais_itu(codigo):\n', H1_NUEVO),
        ('    return PAISES_ITU.get(c.upper(), c)\n', H2_NUEVO),
        ('    return IDIOMAS_EIBI.get(c.upper(), c)\n', H3_NUEVO),
        ('        return datos.decode("utf-8")\n', H4_NUEVO),
        (H5_VIEJO, H5_NUEVO),
        (H6_VIEJO, H6_NUEVO),
        (H7_VIEJO, H7_NUEVO),
        ('def buscar_horarios(con, khz=None, tolerancia=1.0, minuto=None, dia=None, texto="", limite=1000):\n',
         'def buscar_horarios(con, khz=None, tolerancia=1.0, minuto=None, dia=None, texto="", limite=1000,\n'
         '                    fuente=None):\n'),
        ('        if minuto is not None and not en_ventana(r["inicio"], r["fin"], minuto):\n            continue\n',
         '        if fuente and r["fuente"] != fuente:\n            continue\n'
         '        if minuto is not None and not en_ventana(r["inicio"], r["fin"], minuto):\n            continue\n'),
    ],
    "app/radiolog.py": [
        ('("notas", "Notas", 170))\n    LIMITE = 1000\n',
         '("notas", "Notas", 170), ("sitio", "Sitio TX", 140), ("potencia", "kW", 50),\n'
         '                ("fuente", "Fuente", 60))\n    LIMITE = 1000\n'),
        ('_t(r["objetivo"]), _t(r["notas"]))',
         '_t(r["objetivo"]), _t(r["notas"]),\n'
         '                       _t(r["sitio"]), _t(r["potencia"]), _t(r["fuente"]))'),
        ('"hora": tk.StringVar(), "texto": tk.StringVar()}',
         '"hora": tk.StringVar(), "texto": tk.StringVar(), "fuente": tk.StringVar(value=TODOS)}'),
        ('        ttk.Button(acciones, text="Usar en Ingreso", command=self.usar).pack(side="left")\n',
         '        ttk.Button(acciones, text="Usar en Ingreso", command=self.usar).pack(side="left")\n'
         '        ttk.Label(acciones, text="Fuente:").pack(side="left", padx=(16, 4))\n'
         '        self.cb_fuente = ttk.Combobox(acciones, textvariable=self.v["fuente"], state="readonly",\n'
         '                                      width=8, values=[TODOS])\n'
         '        self.cb_fuente.pack(side="left")\n'),
        ('        self.v["tol"].set("1")\n',
         '        self.v["tol"].set("1")\n        self.v["fuente"].set(TODOS)\n'),
        ('self.v["texto"].get(), None)', 'self.v["texto"].get(), None, self._fuente())'),
        ('    def usar(self):\n',
         '    def _fuente(self):\n'
         '        """Fuente elegida en el filtro (None = todas); de paso actualiza la lista de fuentes."""\n'
         '        self.cb_fuente["values"] = [TODOS] + self.db.distintos("horarios", "fuente")\n'
         '        f = self.v["fuente"].get()\n'
         '        return None if f in ("", TODOS) else f\n'
         '\n    def usar(self):\n'),
        ('herramientas.importar_eibi(self.db.con, ruta)',
         'herramientas.importar_horarios(self.db.con, ruta)'),
        ('title="Importar horarios de EiBi",', 'title="Importar horarios (EiBi o swskeds)",'),
        ('("CSV de EiBi", "*.csv")', '("CSV de horarios", "*.csv")'),
        ('text="Importar CSV de EiBi…"', 'text="Importar CSV de horarios…"'),
        ('label="Importar horarios de EiBi…"', 'label="Importar horarios (EiBi / swskeds)…"'),
        ('Baja el CSV de EiBi (www.eibispace.de, p. ej. sked-b26.csv) e impórtalo.',
         'Importa un CSV de EiBi (www.eibispace.de) o de swskeds.'),
    ],
    "app/__init__.py": [
        ('APP_VERSION = "1.3.1"', 'APP_VERSION = "1.4"'),
    ],
    "app/ayuda.py": [
        ('La app no descarga nada sola: tú bajas el archivo y lo importas.',
         'También acepta el CSV de swskeds (el formato se reconoce solo). '
         'La app no descarga nada sola: tú bajas el archivo y lo importas.'),
        ('("Novedades por versión", """\n## 1.3.1\n',
         '("Novedades por versión", """\n'
         '## 1.4\n'
         '• Horarios: ahora también se importa el CSV de swskeds. El formato (EiBi o swskeds) se reconoce '
         'solo por el encabezado.\n'
         '• En swskeds la frecuencia viene en Hz y se convierte a kHz; los días vienen como «.mtwtf.» y se '
         'muestran como Mo-Fr, Sa, etc.\n'
         '• Horarios muestra sitio de transmisión, potencia (kW) y fuente (EiBi, Aoki, HFCC…) cuando el '
         'archivo los trae, y un filtro «Fuente» para ver una sola (el archivo fusionado repite emisiones '
         'que aparecen en varias fuentes).\n'
         '• Los países e idiomas en inglés de swskeds se muestran en español y se pueden buscar con ambos '
         'nombres.\n'
         '• La búsqueda por texto en Horarios es más rápida: el texto se prepara al importar (vuelve a '
         'importar tu CSV para aprovecharlo).\n'
         '\n'
         '## 1.3.1\n'),
    ],
}


def main():
    nuevos = {}
    for ruta, cambios in CAMBIOS.items():
        archivo = RAIZ / ruta
        if not archivo.exists():
            sys.exit(f"No encuentro {ruta}. Ejecuta el parche en la carpeta principal de RadioLog.")
        texto = archivo.read_text(encoding="utf-8")
        for i, (viejo, nuevo) in enumerate(cambios, 1):
            n = texto.count(viejo)
            if n != 1:
                sys.exit(f"{ruta}, cambio {i}: esperaba 1 coincidencia y hay {n}. "
                         "¿Ya aplicaste el parche o editaste ese trozo? No se modificó nada.")
            texto = texto.replace(viejo, nuevo)
        nuevos[archivo] = texto
    for archivo, texto in nuevos.items():
        shutil.copy2(archivo, archivo.with_name(archivo.name + ".bak"))
        archivo.write_text(texto, encoding="utf-8", newline="")
        print(f"Actualizado: {archivo.relative_to(RAIZ)}  (copia: {archivo.name}.bak)")
    print("\nListo: RadioLog 1.4. Vuelve a importar tu CSV de horarios para estrenar las columnas nuevas.")


if __name__ == "__main__":
    main()
