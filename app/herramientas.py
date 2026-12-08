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

from .nucleo import _t, fmt_num, mostrar_frec, normalizar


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


def pais_itu(codigo):
    """'CHL' -> 'Chile'; un código desconocido se devuelve igual."""
    c = (codigo or "").strip()
    return PAISES_ITU.get(c.upper(), c)


def idioma_eibi(codigo):
    """'S' -> 'Español'; un código desconocido se devuelve igual."""
    c = (codigo or "").strip()
    return IDIOMAS_EIBI.get(c.upper(), c)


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
        return datos.decode("utf-8")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def importar_eibi(con, ruta):
    """Reemplaza la tabla `horarios` con el contenido del CSV de EiBi.
    Devuelve (líneas importadas, líneas descartadas)."""
    filas, descartadas = [], 0
    for linea in _leer_texto(ruta).splitlines():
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


def resumen_horarios(con):
    """(cantidad de líneas, texto con el origen del archivo)."""
    n = con.execute("SELECT COUNT(*) FROM horarios").fetchone()[0]
    fila = con.execute("SELECT valor FROM config WHERE clave = 'horarios_origen'").fetchone()
    return n, (fila[0] if fila else "")


def buscar_horarios(con, khz=None, tolerancia=1.0, minuto=None, dia=None, texto="", limite=1000):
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
        if texto and texto not in normalizar(
                f"{r['estacion']} {r['itu']} {pais_itu(r['itu'])} {r['idioma']} "
                f"{idioma_eibi(r['idioma'])} {r['objetivo']} {r['notas']}"):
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
