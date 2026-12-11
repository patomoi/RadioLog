#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Herramientas de RadioLog. No usan interfaz gráfica (solo dependen de nucleo.py),
así que se pueden probar desde la terminal:

  - Horarios de emisoras en onda corta (CSV de EiBi, www.eibispace.de)
  - Informe de recepción listo para copiar y enviar a la emisora
  - Exportación a CSV (Excel / LibreOffice) y a CHIRP (memorias del equipo)
  - Estadísticas y marcas de novedad (país nuevo, estación nueva)
"""

import csv
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .nucleo import (RANGOS, _t, a_khz, a_local, a_utc, banda_metros, fmt_num, mostrar_frec,
                     normalizar, normalizar_hora, num_o_none, validar_sinpo)


# ══════════════════════════════════════════════════════════════════════════
#  1. Horarios de emisoras (CSV de EiBi)
# ══════════════════════════════════════════════════════════════════════════
# El archivo se baja de http://www.eibispace.de (por ejemplo sked-b26.csv) y usa
# ';' como separador, con estas columnas:
#   kHz ; Hora UTC (0000-2400) ; Días ; ITU ; Estación ; Idioma ; Objetivo ;
#   Notas ; Persistencia ; Desde ; Hasta

_DIAS = ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")      # lunes = 0, como datetime.weekday()
_DIA_RE = "Mo|Tu|We|Th|Fr|Sa|Su"

# Códigos ITU de país que usa EiBi -> nombre. Los que no estén aquí se muestran tal cual.
PAISES_ITU = {
    "AFG": "Afganistán", "AFS": "Sudáfrica", "AGL": "Angola", "ALB": "Albania", "ALG": "Argelia",
    "ARG": "Argentina", "ARM": "Armenia", "ARS": "Arabia Saudita", "AUS": "Australia",
    "AUT": "Austria", "AZE": "Azerbaiyán", "B": "Brasil", "BEL": "Bélgica", "BGD": "Bangladés",
    "BLR": "Bielorrusia", "BOL": "Bolivia", "BUL": "Bulgaria", "CAN": "Canadá", "CHL": "Chile",
    "CHN": "China", "CLM": "Colombia", "CME": "Camerún", "COG": "Congo", "CTR": "Costa Rica",
    "CUB": "Cuba", "CVA": "Vaticano", "CYP": "Chipre", "CZE": "Chequia", "D": "Alemania",
    "DNK": "Dinamarca", "DOM": "República Dominicana", "E": "España", "ECU": "Ecuador",
    "EGY": "Egipto", "EST": "Estonia", "ETH": "Etiopía", "F": "Francia", "FIN": "Finlandia",
    "G": "Reino Unido", "GEO": "Georgia", "GHA": "Ghana", "GRC": "Grecia", "GTM": "Guatemala",
    "HND": "Honduras", "HNG": "Hungría", "HOL": "Países Bajos", "HRV": "Croacia", "HTI": "Haití",
    "I": "Italia", "IND": "India", "INS": "Indonesia", "IRL": "Irlanda", "IRN": "Irán",
    "IRQ": "Irak", "ISL": "Islandia", "ISR": "Israel", "J": "Japón", "JOR": "Jordania",
    "KAZ": "Kazajistán", "KEN": "Kenia", "KOR": "Corea del Sur", "KRE": "Corea del Norte",
    "KWT": "Kuwait", "LAO": "Laos", "LBN": "Líbano", "LBY": "Libia", "LTU": "Lituania",
    "LUX": "Luxemburgo", "LVA": "Letonia", "MDA": "Moldavia", "MEX": "México", "MLA": "Malasia",
    "MLT": "Malta", "MNG": "Mongolia", "MRC": "Marruecos", "MYA": "Myanmar", "NIC": "Nicaragua",
    "NIG": "Nigeria", "NOR": "Noruega", "NPL": "Nepal", "NZL": "Nueva Zelanda", "OMA": "Omán",
    "PAK": "Pakistán", "PHL": "Filipinas", "PNR": "Panamá", "POL": "Polonia", "POR": "Portugal",
    "PRG": "Paraguay", "PRU": "Perú", "QAT": "Catar", "ROU": "Rumanía", "RUS": "Rusia",
    "S": "Suecia", "SDN": "Sudán", "SLV": "El Salvador", "SNG": "Singapur", "SRB": "Serbia",
    "SUI": "Suiza", "SVK": "Eslovaquia", "SVN": "Eslovenia", "SYR": "Siria", "THA": "Tailandia",
    "TJK": "Tayikistán", "TKM": "Turkmenistán", "TUN": "Túnez", "TUR": "Turquía", "TWN": "Taiwán",
    "UAE": "Emiratos Árabes Unidos", "UKR": "Ucrania", "URG": "Uruguay", "USA": "Estados Unidos",
    "UZB": "Uzbekistán", "VEN": "Venezuela", "VTN": "Vietnam", "YEM": "Yemen",
}

# Códigos de idioma de EiBi que reconozco con seguridad. Los demás se muestran tal cual.
IDIOMAS_EIBI = {
    "A": "Árabe", "C": "Chino", "E": "Inglés", "F": "Francés", "G": "Alemán", "I": "Italiano",
    "J": "Japonés", "K": "Coreano", "P": "Portugués", "R": "Ruso", "S": "Español", "T": "Turco",
}


# Nombres en inglés (los usa swskeds) -> español. Los que no estén aquí se muestran tal cual.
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
    """'CHL' -> 'Chile'; un código desconocido se devuelve igual."""
    c = (codigo or "").strip()
    return PAISES_ITU.get(c.upper()) or PAISES_EN.get(normalizar(c), c)


def idioma_eibi(codigo):
    """'S' -> 'Español'; un código desconocido se devuelve igual."""
    c = (codigo or "").strip()
    if c.upper() in IDIOMAS_EIBI:
        return IDIOMAS_EIBI[c.upper()]
    # varios juntos: nombres en inglés de swskeds ("French/Arabic/") o códigos de EiBi ("F,E")
    return "".join(IDIOMAS_EIBI.get(p.upper()) or IDIOMAS_EN.get(normalizar(p).strip(), p)
                   for p in re.split(r"([/,])", c))


def minutos(hhmm):
    """Convierte HHMM a minutos desde medianoche; admite 2400 como fin del día."""
    if not isinstance(hhmm, str) or not re.fullmatch(r"\d{4}", hhmm):
        raise ValueError(f"Hora EiBi inválida: {hhmm!r}")
    hora, minuto = int(hhmm[:2]), int(hhmm[2:])
    if hhmm == "2400":
        return 1440
    if hora > 23 or minuto > 59:
        raise ValueError(f"Hora EiBi inválida: {hhmm!r}")
    return hora * 60 + minuto


def fmt_hhmm(m):
    """1440 -> '2400' ; 65 -> '0105'."""
    return f"{m // 60:02d}{m % 60:02d}"


def en_ventana(inicio, fin, minuto):
    """¿El minuto (0-1439) cae dentro de la emisión? Admite ventanas que cruzan la medianoche."""
    if inicio <= fin:
        return inicio <= minuto < fin
    return minuto >= inicio or minuto < fin


def dias_activos(txt):
    """Conjunto de días (lunes=0) en que transmite, o None si es todos los días o no se
    puede interpretar (por ejemplo 'irr', 'alt' o números sueltos)."""
    t = (txt or "").strip()
    if not t:
        return None
    total = set()
    for parte in re.split(r"[,/+&]", t):
        parte = parte.strip()
        if not parte:
            continue
        m = re.fullmatch(rf"({_DIA_RE})\s*-\s*({_DIA_RE})", parte)
        if m:
            a, b = _DIAS.index(m.group(1)), _DIAS.index(m.group(2))
            total.add(a)
            while a != b:
                a = (a + 1) % 7
                total.add(a)
        elif re.fullmatch(rf"(?:{_DIA_RE})+", parte):
            total |= {_DIAS.index(d) for d in re.findall(_DIA_RE, parte)}
        else:
            return None
    return total or None


def _leer_texto(ruta):
    datos = Path(ruta).read_bytes()
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def _filas_eibi(texto):
    """Líneas de un CSV de EiBi -> (filas para la tabla horarios, cantidad descartada)."""
    filas, descartadas = [], 0
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea:
            continue
        campos = linea.split(";")
        try:
            khz = float(campos[0].replace(",", "."))
        except ValueError:
            continue                      # la primera línea trae solo encabezados
        m = re.fullmatch(r"(\d{4})-(\d{4})", campos[1].strip()) if len(campos) > 1 else None
        if len(campos) < 8 or not m:
            descartadas += 1
            continue
        try:
            inicio, fin = minutos(m.group(1)), minutos(m.group(2))
        except ValueError:
            descartadas += 1
            continue
        # 2400 solo tiene sentido como límite final, no como inicio de emisión.
        if inicio >= 1440 or fin > 1440:
            descartadas += 1
            continue
        campos += [""] * (11 - len(campos))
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
    primera = next((linea for linea in texto.splitlines() if linea.strip()), "").lstrip("\ufeff")
    return {"frequency", "on", "off", "station"} <= {c.strip().lower() for c in primera.split(",")}


def _filas_swskeds(texto):
    """CSV de swskeds -> (filas para la tabla horarios, cantidad descartada).
    Las columnas se buscan por nombre, así que el orden en el archivo no importa."""
    import io
    lector = csv.reader(io.StringIO(texto, newline=""))
    cols = {nombre.strip().lstrip("\ufeff").lower(): i for i, nombre in enumerate(next(lector, []))}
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


def resumen_horarios(con):
    """(cantidad de líneas, texto con el origen del archivo)."""
    n = con.execute("SELECT COUNT(*) FROM horarios").fetchone()[0]
    fila = con.execute("SELECT valor FROM config WHERE clave = 'horarios_origen'").fetchone()
    return n, (fila[0] if fila else "")


def buscar_horarios(con, khz=None, tolerancia=1.0, minuto=None, dia=None, texto="", limite=1000,
                    fuente=None):
    """Busca en los horarios. `minuto` (0-1439) y `dia` (lunes=0) son en UTC.
    El texto se busca en estación, país (código ITU o nombre), idioma (código o nombre),
    objetivo y notas. `limite=None` devuelve todo lo que coincida."""
    sql, params = "SELECT * FROM horarios", []
    if khz is not None:
        sql += " WHERE khz BETWEEN ? AND ?"
        params += [khz - tolerancia, khz + tolerancia]
    sql += " ORDER BY khz, inicio"
    texto = normalizar(texto)
    salida = []
    for r in con.execute(sql, params):
        if fuente and r["fuente"] != fuente:
            continue
        if minuto is not None and not en_ventana(r["inicio"], r["fin"], minuto):
            continue
        if dia is not None:
            activos = dias_activos(r["dias"])
            if activos is not None:
                d = dia
                if minuto is not None and r["inicio"] > r["fin"] and minuto < r["fin"]:
                    d = (dia - 1) % 7        # emisión que cruza la medianoche: empezó el día anterior
                if d not in activos:
                    continue
        if texto and texto not in (r["buscar"] or _texto_busqueda(r)):
            continue
        salida.append(r)
        if limite and len(salida) >= limite:
            break
    return salida


# ══════════════════════════════════════════════════════════════════════════
#  2. Informe de recepción
# ══════════════════════════════════════════════════════════════════════════

_SINPO = {
    "es": ("Intensidad de señal", "Interferencia", "Ruido", "Desvanecimiento", "Calidad general"),
    "en": ("Signal strength", "Interference", "Noise", "Propagation disturbance", "Overall merit"),
}


def desglose_sinpo(codigo, idioma="es"):
    """'45434' -> 'Intensidad de señal 4, Interferencia 5, ...'. Acepta SIO de 3 dígitos."""
    n = _SINPO[idioma]
    if len(codigo) == 5:
        pares = zip(n, codigo)
    elif len(codigo) == 3:
        pares = zip((n[0], n[1], n[4]), codigo)
    else:
        return ""
    return ", ".join(f"{nombre} {d}" for nombre, d in pares)


def informe_recepcion(fila, yo=None, idioma="es"):
    """Texto de un informe de recepción (asunto + cuerpo) para la escucha `fila`.
    `yo` es un dict con nombre, indicativo, qth y correo (lo que falte queda entre [corchetes])."""
    yo = yo or {}
    en = idioma == "en"

    def mio(clave, marcador):
        return (yo.get(clave) or "").strip() or marcador

    estacion = _t(fila["estacion"]) or ("[station]" if en else "[estación]")
    frec = mostrar_frec(fila["frecuencia_khz"], fila["banda"])
    if fila["banda_m"]:
        frec += f" ({fila['banda_m']})"
    hora = _t(fila["hora_utc"])
    momento = (f"{fila['fecha_utc']} {hora}".strip()) + (" UTC" if hora else "")
    sinpo = _t(fila["sinpo"])
    if sinpo:
        detalle = desglose_sinpo(sinpo, idioma)
        sinpo = f"{sinpo} ({detalle})" if detalle else sinpo
    solar = " · ".join(f"{n} {fmt_num(fila[c])}" for n, c in (("SFI", "sfi"), ("K", "k"), ("A", "a"))
                       if fila[c] is not None)
    etiquetas = (
        (("Station", "Frequency", "Date and time (UTC)", "Language", "Transmitter site", "Mode",
          "Signal quality (SINPO)", "Receiver", "Antenna", "Solar conditions")
         if en else
         ("Estación", "Frecuencia", "Fecha y hora (UTC)", "Idioma", "Sitio de transmisión", "Modo",
          "Calidad (SINPO)", "Receptor", "Antena", "Condiciones solares")))
    valores = (estacion, frec, momento, _t(fila["idioma"]), _t(fila["sitio_tx"]), _t(fila["modo"]),
               sinpo, _t(fila["radio"]), _t(fila["antena"]), solar)
    datos = "\n".join("  " + (e + ":").ljust(26) + v for e, v in zip(etiquetas, valores) if v)
    notas = _t(fila["notas"]).strip()
    qth = mio("qth", "[your location]" if en else "[tu ubicación]")
    firma = "\n".join(x for x in (mio("nombre", "[your name]" if en else "[tu nombre]"),
                                   (yo.get("indicativo") or "").strip(),
                                   (yo.get("correo") or "").strip()) if x)
    if en:
        return (
            f"Subject: Reception report – {estacion} – {frec} – {momento}\n\n"
            f"Dear {estacion} team,\n\n"
            f"I am writing from {qth} to report the reception of your broadcast with the "
            f"following details:\n\n{datos}\n\n"
            f"Remarks / content heard:\n  {notas or '(no remarks)'}\n\n"
            "I would greatly appreciate a confirmation of reception (QSL card or verification "
            "letter). I can provide more details of what I heard if you need them.\n\n"
            f"Kind regards,\n{firma}\n")
    return (
        f"Asunto: Informe de recepción – {estacion} – {frec} – {momento}\n\n"
        f"Estimados señores de {estacion}:\n\n"
        f"Les escribo desde {qth} para informarles que recibí su emisión con los siguientes "
        f"datos:\n\n{datos}\n\n"
        f"Observaciones / contenido escuchado:\n  {notas or '(sin observaciones)'}\n\n"
        "Agradecería mucho recibir una confirmación de recepción (tarjeta QSL o carta de "
        "verificación). Con gusto puedo enviar más detalles de lo que escuché.\n\n"
        f"Atentamente,\n{firma}\n")


# ══════════════════════════════════════════════════════════════════════════
#  3. Exportaciones
# ══════════════════════════════════════════════════════════════════════════

_COLUMNAS_CSV = ("fecha_utc", "hora_utc", "fecha_local", "hora_local", "banda", "banda_m",
                 "frecuencia", "unidad", "estacion", "pais", "idioma", "sitio_tx", "tipo", "modo",
                 "sinpo", "radio", "antena", "sfi", "k", "a", "rds", "qsl", "informe_enviado",
                 "qsl_fecha", "notas")


def _num(v):
    """Número con coma decimal, que es lo que esperan Excel y LibreOffice en español."""
    return "" if v is None else fmt_num(v).replace(".", ",")


def _celda(valor):
    """Texto seguro para una planilla: si empieza como una fórmula (= + - @), Excel la
    ejecutaría; el apóstrofo inicial la deja como texto."""
    s = _t(valor)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def exportar_escuchas_csv(ruta, filas):
    """CSV con ';' y UTF-8 con BOM (se abre bien con doble clic en Excel). Devuelve la cantidad."""
    n = 0
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(_COLUMNAS_CSV)
        for r in filas:
            fm = r["banda"] == "FM"
            frec = r["frecuencia_khz"] / 1000 if fm else r["frecuencia_khz"]
            fila = []
            for c in _COLUMNAS_CSV:
                if c == "frecuencia":
                    fila.append(_num(round(frec, 3)))
                elif c == "unidad":
                    fila.append("MHz" if fm else "kHz")
                elif c in ("sfi", "k", "a"):
                    fila.append(_num(r[c]))
                else:
                    fila.append(_celda(r[c]))
            w.writerow(fila)
            n += 1
    return n


# ══════════════════════════════════════════════════════════════════════════
#  3b. Importación de escuchas desde CSV (el mismo formato que se exporta)
# ══════════════════════════════════════════════════════════════════════════
# Estándar: las columnas de _COLUMNAS_CSV, separadas por ';' (al importar también se aceptan
# ',' y tabulador), una escucha por fila. Solo «banda» y «frecuencia» son obligatorias.

import io as _io

_OBLIGATORIAS_CSV = ("banda", "frecuencia")
_CATALOGOS_CSV = (("idioma", "idiomas"), ("tipo", "tipos_recepcion"), ("modo", "modos"),
                  ("radio", "radios"), ("antena", "antenas"))
MAX_LISTA_CSV = 12


def _nombre_columna(texto):
    """'Estación ' -> 'estacion' ; 'Sitio TX' -> 'sitio_tx'."""
    return normalizar(texto).strip().replace(" ", "_")


def _limpiar_celda(valor):
    """Texto de una celda, sin espacios sobrantes y sin el apóstrofo que la exportación pone
    delante de lo que Excel tomaría por una fórmula (= + - @)."""
    s = (valor or "").strip()
    if s[:1] == "'" and s[1:2] in ("=", "+", "-", "@", "\t", "\r"):
        s = s[1:]
    return s


def _fecha_csv(txt):
    """-> ('AAAA-MM-DD', día_primero). Acepta AAAA-MM-DD, AAAA/MM/DD, DD/MM/AAAA y DD-MM-AAAA."""
    t = txt.strip()
    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", t)
    if m:
        a, mes, d = m.groups()
        dia_primero = False
    else:
        m = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", t)
        if not m:
            raise ValueError(f"fecha inválida {t!r} (usa AAAA-MM-DD)")
        d, mes, a = m.groups()
        dia_primero = True
    try:
        return datetime(int(a), int(mes), int(d)).strftime("%Y-%m-%d"), dia_primero
    except ValueError:
        raise ValueError(f"la fecha {t!r} no existe") from None


def _hora_csv(txt):
    """'23:05', '2305' o '23:05:41' -> 'HH:MM'."""
    t = txt.strip()
    if re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", t):
        t = t[:-3]
    return normalizar_hora(t)


def _si_no_csv(txt):
    t = normalizar(txt).strip()
    if not t:
        return ""
    if t in ("si", "yes", "true", "1"):
        return "Sí"
    if t in ("no", "false", "0"):
        return "No"
    raise ValueError(f"{txt!r} debe ser Sí o No")


def _khz_csv(txt, banda, unidad):
    """Frecuencia del archivo -> kHz. Sin «unidad», MW/SW se leen en kHz y FM en MHz."""
    t = txt.strip().replace(",", ".")
    u = normalizar(unidad).strip()
    if u in ("khz", "mhz"):
        try:
            v = float(t)
        except ValueError:
            raise ValueError("la frecuencia debe ser un número") from None
        if banda == "FM":
            v = v if u == "mhz" else v / 1000
        else:
            v = v * 1000 if u == "mhz" else v
        t = fmt_num(round(v, 6))
    return a_khz(t, banda)


def _detectar_separador(texto):
    primera = next((linea for linea in texto.splitlines() if linea.strip()), "")
    mejor, puntos = ";", -1
    for sep in (";", ",", "\t"):
        campos = next(csv.reader([primera], delimiter=sep), [])
        n = sum(1 for c in campos if _nombre_columna(c) in _COLUMNAS_CSV)
        if n > puntos:
            mejor, puntos = sep, n
    return mejor


def _registro_csv(g):
    """Una fila del CSV (`g(columna)` devuelve su texto) -> (dict para la tabla escuchas,
    cuántas fechas venían con el día primero). Lanza ValueError con el motivo."""
    dia_primero = 0

    def leer(nombre, funcion):
        try:
            return funcion(g(nombre))
        except ValueError as e:
            raise ValueError(f"{nombre}: {e}") from None

    def fecha(txt):
        nonlocal dia_primero
        if not txt:
            return ""
        iso, dp = _fecha_csv(txt)
        dia_primero += dp
        return iso

    def hora(txt):
        return _hora_csv(txt) if txt else ""

    def numero(nombre):
        return leer(nombre, lambda t: num_o_none(t, nombre.upper()))

    banda = g("banda").upper()
    if banda not in RANGOS:
        raise ValueError("banda: debe ser MW, SW o FM")
    if not g("frecuencia"):
        raise ValueError("frecuencia: falta el dato")
    khz = leer("frecuencia", lambda t: _khz_csv(t, banda, g("unidad")))

    f_utc, h_utc = leer("fecha_utc", fecha), leer("hora_utc", hora)
    f_loc, h_loc = leer("fecha_local", fecha), leer("hora_local", hora)
    try:
        if not f_utc and f_loc:
            f_utc, h_utc = a_utc(f_loc, h_loc) if h_loc else (f_loc, "")
        elif f_utc and h_utc and not f_loc:
            f_loc, h_loc = a_local(f_utc, h_utc)
        elif f_utc and not f_loc:
            f_loc = f_utc
    except (ValueError, OSError, OverflowError):
        raise ValueError("fecha u hora fuera de rango") from None

    k = numero("k")
    if k is not None and not 0 <= k <= 9:
        raise ValueError("k: debe estar entre 0 y 9")
    sfi, a = numero("sfi"), numero("a")
    sinpo = leer("sinpo", validar_sinpo)
    rds = leer("rds", _si_no_csv) if banda == "FM" else None
    qsl = leer("qsl", _si_no_csv) if banda != "FM" else None
    informe = leer("informe_enviado", fecha)
    qsl_fecha = leer("qsl_fecha", fecha)

    return {
        "fecha_utc": f_utc, "hora_utc": h_utc, "fecha_local": f_loc, "hora_local": h_loc,
        "banda": banda,
        "banda_m": (g("banda_m") or banda_metros(khz)) if banda == "SW" else None,
        "frecuencia_khz": khz,
        "estacion": g("estacion"), "pais": g("pais"), "idioma": g("idioma"),
        "sitio_tx": g("sitio_tx"), "tipo": g("tipo"), "modo": g("modo"),
        "sinpo": sinpo, "radio": g("radio"), "antena": g("antena"),
        "sfi": sfi, "k": k, "a": a, "rds": rds, "qsl": qsl,
        "informe_enviado": informe, "qsl_fecha": qsl_fecha,
        "notas": g("notas"),
    }, dia_primero


class InformeCSV:
    """Resultado de leer un CSV de escuchas: qué se importaría y qué no."""

    def __init__(self, ruta):
        self.ruta = ruta
        self.codificacion = ""
        self.separador = ";"
        self.leidas = 0
        self.registros = []          # escuchas listas para insertar
        self.repetidas = 0           # ya estaban en la base
        self.errores = []            # (fila, motivo)
        self.columnas = []           # columnas reconocidas
        self.ignoradas = []          # columnas que no son del estándar
        self.dia_primero = 0         # fechas escritas como DD/MM/AAAA
        self.nuevos = {}             # tabla de catálogo -> nombres nuevos
        self.aplicado = False
        self.respaldo = None

    def hay_algo(self):
        return bool(self.registros)

    def texto(self):
        sep = "tabulador" if self.separador == "\t" else self.separador
        L = [f"Archivo: {Path(self.ruta).name}   ·   {self.codificacion}, separador «{sep}»", ""]
        verbo = "importadas" if self.aplicado else "por importar"
        L += ["ESCUCHAS",
              f"  Filas leídas:           {self.leidas}",
              f"  Nuevas ({verbo}): {len(self.registros)}",
              f"  Ya existían (omitidas): {self.repetidas}",
              f"  Con errores (omitidas): {len(self.errores)}", ""]
        if self.dia_primero:
            L += ["AVISOS",
                  f"  • {self.dia_primero} fechas escritas como DD/MM/AAAA se leyeron con el día primero.",
                  "    Si tus fechas vienen como mes/día, corrígelas en el archivo antes de importar.", ""]
        if self.errores:
            L.append("ERRORES (esas filas no se importan; la fila 1 es el encabezado)")
            L += [f"  • fila {n}: {motivo}" for n, motivo in self.errores[:MAX_LISTA_CSV]]
            if len(self.errores) > MAX_LISTA_CSV:
                L.append(f"  … y {len(self.errores) - MAX_LISTA_CSV} más")
            L.append("")
        if self.ignoradas:
            L += ["COLUMNAS IGNORADAS (no son del estándar)", "  " + ", ".join(self.ignoradas), ""]
        if self.nuevos:
            L.append("SE AGREGARÁN A LOS CATÁLOGOS" if not self.aplicado else "AGREGADOS A LOS CATÁLOGOS")
            for tabla, nombres in self.nuevos.items():
                L.append(f"  • {tabla}: " + ", ".join(nombres))
            L.append("")
        if self.respaldo:
            L.append(f"Respaldo de la base antes de importar: {Path(self.respaldo).name}")
        return "\n".join(L).rstrip() + "\n"

    def resumen(self):
        partes = [f"{len(self.registros)} escuchas importadas"]
        if self.repetidas:
            partes.append(f"{self.repetidas} ya existían")
        if self.errores:
            partes.append(f"{len(self.errores)} filas con errores omitidas")
        txt = "; ".join(partes) + "."
        if self.respaldo:
            txt += f"\n\nRespaldo: {Path(self.respaldo).name}"
        return txt


def leer_csv_escuchas(ruta, con):
    """Lee un CSV de escuchas y arma un InformeCSV (vista previa: no escribe nada).
    Lanza ValueError si el archivo no tiene el formato de RadioLog."""
    inf = InformeCSV(ruta)
    datos = Path(ruta).read_bytes()
    try:
        texto, inf.codificacion = datos.decode("utf-8-sig"), "UTF-8"
    except UnicodeDecodeError:
        texto, inf.codificacion = datos.decode("latin-1"), "Latin-1"
    if not texto.strip():
        raise ValueError("El archivo está vacío.")
    inf.separador = _detectar_separador(texto)
    try:
        lector = csv.reader(_io.StringIO(texto, newline=""), delimiter=inf.separador)
        encabezado = next((f for f in lector if any(c.strip() for c in f)), [])
        cols = {}
        for i, nombre in enumerate(encabezado):
            k = _nombre_columna(nombre)
            if not k:
                continue
            if k not in _COLUMNAS_CSV:
                inf.ignoradas.append(nombre.strip())
            elif k not in cols:
                cols[k] = i
        faltan = [c for c in _OBLIGATORIAS_CSV if c not in cols]
        if faltan:
            raise ValueError("Este archivo no tiene el formato de RadioLog: falta la columna "
                             + ", ".join(faltan) + ".\n\nColumnas del estándar: " + ", ".join(_COLUMNAS_CSV)
                             + ".\nLo más simple es partir de un archivo exportado con "
                               "Archivo > Exportar todas las escuchas a CSV…")
        inf.columnas = list(cols)
        previas = {(r[0] or "", r[1] or "", r[2], round(r[3], 3), r[4] or "") for r in con.execute(
            "SELECT fecha_utc, hora_utc, banda, frecuencia_khz, estacion FROM escuchas")}
        for n, fila in enumerate(lector, start=2):
            if not any(c.strip() for c in fila):
                continue
            inf.leidas += 1

            def g(columna, fila=fila):
                i = cols.get(columna)
                return _limpiar_celda(fila[i]) if i is not None and i < len(fila) else ""

            try:
                reg, dp = _registro_csv(g)
            except ValueError as e:
                inf.errores.append((n, str(e)))
                continue
            inf.dia_primero += dp
            llave = (reg["fecha_utc"], reg["hora_utc"], reg["banda"],
                     round(reg["frecuencia_khz"], 3), reg["estacion"])
            if llave in previas:
                inf.repetidas += 1
                continue
            inf.registros.append(reg)
    except csv.Error as e:
        raise ValueError(f"No se pudo leer el archivo como CSV: {e}") from None
    for campo, tabla in _CATALOGOS_CSV:
        existentes = {r[0] for r in con.execute(f"SELECT nombre FROM {tabla}")}
        nuevos = sorted({r[campo] for r in inf.registros if r[campo]} - existentes)
        if nuevos:
            inf.nuevos[tabla] = nuevos
    return inf


def aplicar_importacion_csv(db, inf):
    """Guarda las escuchas del informe (antes hace un respaldo de la base). Todo o nada:
    si algo falla, no queda ninguna parte aplicada. Devuelve cuántas escuchas importó."""
    if not inf.registros:
        return 0
    inf.respaldo = db.respaldar()
    columnas = list(inf.registros[0])
    sql = (f"INSERT INTO escuchas ({', '.join(columnas)}) "
           f"VALUES ({', '.join('?' for _ in columnas)})")
    with db.con:
        db.con.executemany(sql, [tuple(r[c] for c in columnas) for r in inf.registros])
        for tabla, nombres in inf.nuevos.items():
            db.con.executemany(f"INSERT OR IGNORE INTO {tabla} (nombre) VALUES (?)",
                               [(nombre,) for nombre in nombres])
    inf.aplicado = True
    return len(inf.registros)


_ENCABEZADO_CHIRP = ["Location", "Name", "Frequency", "Duplex", "Offset", "Tone", "rToneFreq",
                     "cToneFreq", "DtcsCode", "DtcsPolarity", "RxDtcsCode", "CrossMode", "Mode",
                     "TStep", "Skip", "Power", "Comment", "URCALL", "RPT1CALL", "RPT2CALL", "DVCODE"]
_MODOS_CHIRP = {"FM": "FM", "NFM": "NFM", "AM": "AM"}


def _nombre_chirp(texto, largo=8):
    t = unicodedata.normalize("NFD", texto or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9 ./+-]", "", t).strip().upper()[:largo]


def _tono_chirp(tono):
    """'88.5' -> ('Tone', 88.5) ; 'D023N' -> ('DTCS', '023', 'NN') ; otro -> None."""
    t = re.sub(r"^DCS\s*", "D", (tono or "").strip().upper().replace(",", ".").replace("HZ", "").strip())
    m = re.fullmatch(r"D(\d{3})([NI])?", t)
    if m:
        return ("DTCS", m.group(1), "RR" if m.group(2) == "I" else "NN")
    try:
        v = float(t)
    except ValueError:
        return None
    return ("Tone", v) if 67 <= v <= 260 else None


def exportar_chirp(ruta, filas):
    """CSV genérico de CHIRP con las frecuencias VHF/UHF en FM, NFM o AM.
    Devuelve (exportadas, omitidas). Los modos digitales (DMR, P25...) no se exportan.
    Fuera de los radioaficionados se marca Duplex 'off' para que el equipo no transmita ahí."""
    exportadas = omitidas = 0
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(_ENCABEZADO_CHIRP)
        for r in filas:
            modo = _MODOS_CHIRP.get(_t(r["modo"]).strip().upper())
            if modo is None:
                omitidas += 1
                continue
            exportadas += 1
            tono, r_tono, c_tono, dcs, pol = "", "88.5", "88.5", "023", "NN"
            t = _tono_chirp(r["tono"])
            if t and t[0] == "Tone":
                tono, r_tono, c_tono = "Tone", f"{t[1]:.1f}", f"{t[1]:.1f}"
            elif t:
                tono, dcs, pol = "DTCS", t[1], t[2]
            duplex = "" if _t(r["servicio"]) == "Radioaficionados" else "off"
            comentario = " · ".join(x for x in (_t(r["servicio"]), _t(r["ciudad"]), _t(r["tono"])) if x)
            w.writerow([exportadas, _nombre_chirp(r["institucion"] or r["servicio"]),
                        f"{r['frecuencia_mhz']:.6f}", duplex, "0.000000", tono, r_tono, c_tono,
                        dcs, pol, dcs, "Tone->Tone", modo, "5.00", "", "", comentario,
                        "", "", "", ""])
    return exportadas, omitidas


# ══════════════════════════════════════════════════════════════════════════
#  4. Novedades y estadísticas
# ══════════════════════════════════════════════════════════════════════════

def novedades(con):
    """{id de escucha: '★ País' | '★ Estación' | '★ País y estación'} para la PRIMERA vez
    que registraste cada país y cada estación (en orden cronológico). Las escuchas sin
    fecha se consideran las últimas, para que no le quiten la marca a las que sí tienen."""
    paises, estaciones, marcas = set(), set(), {}
    for r in con.execute("SELECT id, estacion, pais FROM escuchas "
                         "ORDER BY COALESCE(fecha_utc, '') = '', fecha_utc, hora_utc, id"):
        p, e = normalizar(r["pais"]), normalizar(r["estacion"])
        nuevo_p, nuevo_e = bool(p) and p not in paises, bool(e) and e not in estaciones
        paises.add(p)
        estaciones.add(e)
        if nuevo_p and nuevo_e:
            marcas[r["id"]] = "★ País y estación"
        elif nuevo_p:
            marcas[r["id"]] = "★ País"
        elif nuevo_e:
            marcas[r["id"]] = "★ Estación"
    return marcas


def aviso_guardado(con, valores):
    """Texto para mostrar al guardar una escucha nueva (se llama ANTES de insertarla):
    novedades (★) y si ya tenías esa estación en esa frecuencia (↺)."""
    partes = []
    estacion, pais = _t(valores.get("estacion")).strip(), _t(valores.get("pais")).strip()
    if estacion:
        clave = normalizar(estacion)
        previas = [r for r in con.execute(
            "SELECT fecha_utc, hora_utc, estacion FROM escuchas WHERE banda = ? "
            "AND ABS(frecuencia_khz - ?) < 0.01 ORDER BY fecha_utc DESC, hora_utc DESC",
            (valores["banda"], valores["frecuencia_khz"])) if normalizar(r["estacion"]) == clave]
        if previas:
            u = previas[0]
            veces = "1 vez" if len(previas) == 1 else f"{len(previas)} veces"
            partes.append(f"↺ Ya la tenías en esta frecuencia ({veces}); última: "
                          f"{u['fecha_utc']} {u['hora_utc']}".rstrip() + (" UTC" if u["hora_utc"] else ""))
        if not any(normalizar(r[0]) == clave for r in con.execute("SELECT DISTINCT estacion FROM escuchas")):
            partes.append("★ Estación nueva en tu registro")
    if pais and not any(normalizar(r[0]) == normalizar(pais)
                        for r in con.execute("SELECT DISTINCT pais FROM escuchas")):
        partes.append(f"★ País nuevo: {pais}")
    return "   ·   ".join(partes)


def _contar(valores):
    """[(texto, cantidad)] de mayor a menor; 'Chile' y 'chile' cuentan como lo mismo."""
    cuenta = {}
    for v in valores:
        v = _t(v).strip()
        if not v:
            continue
        k = normalizar(v)
        if k in cuenta:
            cuenta[k][1] += 1
        else:
            cuenta[k] = [v, 1]
    return sorted(((d, n) for d, n in cuenta.values()), key=lambda x: (-x[1], normalizar(x[0])))


def _barras(pares, ancho=28, porcentaje=False):
    if not pares:
        return ["  (sin datos)"]
    maximo = max(v for _, v in pares) or 1
    total = sum(v for _, v in pares) or 1
    etiqueta = max(len(str(k)) for k, _ in pares)
    lineas = []
    for k, v in pares:
        barra = "█" * max(1, round(v / maximo * ancho)) if v else ""
        extra = f" ({v * 100 / total:.0f}%)" if porcentaje else ""
        lineas.append(f"  {str(k):<{etiqueta}}  {barra} {v}{extra}")
    return lineas


def reporte_estadisticas(con):
    """Informe de texto con barras, listo para mostrar en una ventana monoespaciada."""
    filas = con.execute("SELECT * FROM escuchas").fetchall()
    if not filas:
        return "Todavía no hay escuchas registradas."
    estaciones = _contar(f["estacion"] for f in filas)
    paises = _contar(f["pais"] for f in filas)
    fechas = sorted(f["fecha_utc"] for f in filas if f["fecha_utc"])
    rango = f"{fechas[0]}  /  {fechas[-1]}" if fechas else "(ninguna escucha tiene fecha)"
    out = ["RESUMEN", "=" * 60,
           f"  Escuchas registradas:  {len(filas):,}",
           f"  Estaciones distintas:  {len(estaciones):,}",
           f"  Países distintos:      {len(paises):,}",
           f"  Días con escuchas:     {len(set(fechas)):,}",
           f"  Primera / última:      {rango}", ""]

    out += ["POR BANDA", "-" * 60]
    por_banda = [(b, sum(1 for f in filas if f["banda"] == b)) for b in ("MW", "SW", "FM")]
    out += _barras([x for x in por_banda if x[1]], porcentaje=True) + [""]

    metros = _contar(f["banda_m"] for f in filas if f["banda"] == "SW")
    if metros:
        orden = sorted(metros, key=lambda x: -int(re.sub(r"\D", "", x[0]) or 0))
        out += ["ONDA CORTA POR BANDA DE METROS", "-" * 60] + _barras(orden) + [""]

    por_mes = {}
    for f in filas:
        if f["fecha_utc"]:
            por_mes[f["fecha_utc"][:7]] = por_mes.get(f["fecha_utc"][:7], 0) + 1
    out += ["ÚLTIMOS 12 MESES", "-" * 60] + _barras(sorted(por_mes.items())[-12:]) + [""]

    por_hora = [0] * 24
    for f in filas:
        h = _t(f["hora_utc"])[:2]
        if h.isdigit() and int(h) < 24:
            por_hora[int(h)] += 1
    out += ["POR HORA UTC", "-" * 60] + _barras([(f"{h:02d}h", n) for h, n in enumerate(por_hora)]) + [""]

    out += ["PAÍSES MÁS ESCUCHADOS (15)", "-" * 60] + _barras(paises[:15]) + [""]
    out += ["ESTACIONES MÁS ESCUCHADAS (15)", "-" * 60] + _barras(estaciones[:15]) + [""]

    distintos = []
    for b in ("MW", "SW", "FM"):
        n = len(_contar(f["pais"] for f in filas if f["banda"] == b))
        if n:
            distintos.append((b, n))
    out += ["PAÍSES DISTINTOS POR BANDA", "-" * 60] + _barras(distintos) + [""]

    enviados = [f for f in filas if _t(f["informe_enviado"])]
    recibidas = [f for f in filas if _t(f["qsl"]) == "Sí" or _t(f["qsl_fecha"])]
    ids_recibidas = {f["id"] for f in recibidas}
    pendientes = [f for f in enviados if f["id"] not in ids_recibidas]
    out += ["SEGUIMIENTO DE QSL", "-" * 60,
            f"  Informes enviados:       {len(enviados)}",
            f"  QSL recibidas:           {len(recibidas)}",
            f"  Enviados sin respuesta:  {len(pendientes)}"]
    return "\n".join(out)
