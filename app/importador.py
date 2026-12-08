#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Importador de RadioLog: lee tu planilla (.ods o .xlsx) y la pasa a radiolog.db.

Desde la ventana:   Archivo > Importar desde Excel / ODS…   (muestra primero una vista previa)
Desde la terminal, en la carpeta principal (donde está radiolog.pyw):
    python3 -m app.importador RadioLog_2026.ods             (solo vista previa)
    python3 -m app.importador RadioLog_2026.ods --aplicar   (importa de verdad)
    (en Windows: python en vez de python3)

- No necesita pandas: el .ods se lee directamente. Para .xlsx hace falta openpyxl.
- Antes de importar de verdad se hace un respaldo de la base.
- Se puede importar la misma planilla varias veces: lo que ya existe se omite.
"""

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, time
from pathlib import Path

from .nucleo import (RANGOS, BaseDatos, a_khz, a_utc, banda_metros,
                       normalizar, normalizar_hora, validar_fecha, validar_sinpo)

# Hoja de la planilla -> banda
HOJAS_LOG = {"log mw": "MW", "log sw bc": "SW", "log sw ham": "SW", "log fm bc": "FM"}

# Encabezado de columna (sin tildes ni símbolos) -> campo interno
ALIAS = {
    "fecha": "fecha", "horalocal": "hora_local", "horautc": "hora_utc",
    "freckhz": "frec", "frecmhz": "frec", "frecuencia": "frec",
    "banda": "banda_m", "estacion": "estacion", "pais": "pais", "sitiotx": "sitio_tx",
    "idioma": "idioma", "tipo": "tipo", "modo": "modo", "sinpo": "sinpo",
    "radio": "radio", "antena": "antena", "sfi": "sfi", "k": "k", "a": "a",
    "notas": "notas", "qsl": "qsl", "rds": "rds",
}

# Ortografía de idiomas (clave sin tildes y en minúsculas)
IDIOMAS = {
    "portuges": "Portugués", "portugues": "Portugués", "ingles": "Inglés", "arabe": "Árabe",
    "japones": "Japonés", "espanol": "Español", "frances": "Francés", "aleman": "Alemán",
    "chino": "Chino", "ruso": "Ruso", "esperanto": "Esperanto", "italiano": "Italiano",
    "coreano": "Coreano", "turco": "Turco",
}

# Si una fila no tiene frecuencia pero sí alguno de estos, es un dato perdido y se avisa
CAMPOS_CON_CONTENIDO = ("frec", "fecha", "estacion", "pais", "sitio_tx", "idioma", "sinpo", "notas")

MAX_LISTA = 12   # cuántos avisos se listan en el informe antes de resumir


# ══════════════════════════════════════════════════════════════════════════
#  1. LECTORES DE PLANILLAS  ->  {nombre_hoja: [(n_fila, [valores...]), ...]}
#     Solo se devuelven las filas que tienen algo escrito.
# ══════════════════════════════════════════════════════════════════════════

_OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
_TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
MAX_COLUMNAS = 40


def _valor_celda_ods(celda):
    tipo = celda.get(_OFFICE + "value-type")
    if tipo is None:
        return None
    if tipo in ("float", "percentage", "currency"):
        return float(celda.get(_OFFICE + "value"))
    if tipo == "date":
        return date.fromisoformat(celda.get(_OFFICE + "date-value")[:10])
    if tipo == "time":
        m = re.fullmatch(r"PT(\d+)H(\d+)M(\d+)(?:\.\d+)?S", celda.get(_OFFICE + "time-value", ""))
        return time(int(m.group(1)) % 24, int(m.group(2)), int(m.group(3))) if m else None
    if tipo == "boolean":
        return celda.get(_OFFICE + "boolean-value") == "true"
    texto = celda.get(_OFFICE + "string-value")
    if texto is None:
        texto = "\n".join("".join(p.itertext()) for p in celda.findall(_TEXT + "p"))
    return texto


def leer_ods(ruta):
    """Lee un .ods en streaming. Las filas vacías repetidas (típico: un millón de filas
    con formato) no se expanden, así que es rápido aunque la hoja sea enorme."""
    hojas, nombre, fila, n_fila = {}, None, [], 0
    with zipfile.ZipFile(ruta) as z, z.open("content.xml") as f:
        for evento, el in ET.iterparse(f, events=("start", "end")):
            if evento == "start":
                if el.tag == _TABLE + "table":
                    nombre, n_fila = el.get(_TABLE + "name"), 0
                    hojas[nombre] = []
                continue
            if el.tag in (_TABLE + "table-cell", _TABLE + "covered-table-cell"):
                repetidas = int(el.get(_TABLE + "number-columns-repeated", "1"))
                valor = _valor_celda_ods(el) if el.tag == _TABLE + "table-cell" else None
                fila.extend([valor] * min(repetidas, MAX_COLUMNAS - len(fila)))
                el.clear()
            elif el.tag == _TABLE + "table-row":
                repetidas = int(el.get(_TABLE + "number-rows-repeated", "1"))
                if any(v not in (None, "") for v in fila):
                    for i in range(min(repetidas, 1000)):
                        hojas[nombre].append((n_fila + i + 1, list(fila)))
                n_fila += repetidas
                fila = []
                el.clear()
    return hojas


def leer_xlsx(ruta):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise RuntimeError("Para leer .xlsx instala openpyxl (pip install openpyxl) "
                           "o guarda la planilla como .ods.") from None
    wb = load_workbook(ruta, read_only=True, data_only=True)
    hojas = {}
    for ws in wb.worksheets:
        filas, vacias = [], 0
        for n, fila in enumerate(ws.iter_rows(values_only=True), start=1):
            if any(v not in (None, "") for v in fila):
                filas.append((n, list(fila)[:MAX_COLUMNAS]))
                vacias = 0
            else:
                vacias += 1
                if vacias > 500:   # hojas con formato hasta la fila 1.048.576
                    break
        hojas[ws.title] = filas
    wb.close()
    return hojas


def leer_hojas(ruta):
    ext = Path(ruta).suffix.lower()
    if ext == ".ods":
        return leer_ods(ruta)
    if ext in (".xlsx", ".xlsm"):
        return leer_xlsx(ruta)
    raise ValueError("Formato no soportado: usa un archivo .ods o .xlsx.")


# ══════════════════════════════════════════════════════════════════════════
#  2. LIMPIEZA DE VALORES
# ══════════════════════════════════════════════════════════════════════════

def _vacio(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _texto(v):
    if _vacio(v):
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _fecha(v):
    if _vacio(v):
        return ""
    if isinstance(v, date):          # también cubre datetime
        return v.strftime("%Y-%m-%d")
    return validar_fecha(str(v))


def _hora(v, fraccion_de_dia=False):
    """'HH:MM', o '' si no hay nada. Acepta 2300, 5 (= 00:05), '23:05' y horas reales."""
    if _vacio(v):
        return ""
    if isinstance(v, (datetime, time)):
        return v.strftime("%H:%M")
    if isinstance(v, (int, float)):
        if fraccion_de_dia and 0 <= v < 1:      # hora guardada como fracción de día
            minutos = round(v * 1440) % 1440
            return f"{minutos // 60:02d}:{minutos % 60:02d}"
        return normalizar_hora(str(int(v)))
    return normalizar_hora(str(v))


def _numero(v):
    if _vacio(v):
        return None
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        raise ValueError(f"no es un número: {v!r}") from None


def _si_no(v):
    t = _texto(v)
    return {"si": "Sí", "no": "No"}.get(normalizar(t), t)


def _frecuencia(v, banda):
    """-> (khz, corregida). En FM, 875 se interpreta como 87.5 MHz."""
    if _vacio(v):
        raise ValueError("sin frecuencia")
    try:
        x = float(str(v).lower().replace("khz", "").replace("mhz", "").replace(",", ".").strip())
    except ValueError:
        raise ValueError(f"frecuencia ilegible: {v!r}") from None
    corregida = banda == "FM" and x > RANGOS["FM"][1]
    if corregida:
        x /= 10
    try:
        return a_khz(str(x), banda), corregida
    except ValueError:
        raise ValueError(f"frecuencia fuera de rango para {banda}: {v!r}") from None


# ══════════════════════════════════════════════════════════════════════════
#  3. INFORME
# ══════════════════════════════════════════════════════════════════════════

class Informe:
    def __init__(self, ruta):
        self.ruta = ruta
        self.hojas = {}            # nombre -> {"leidas", "nuevas", "repetidas"}
        self.registros = []        # escuchas listas para insertar
        self.emisoras = []         # emisoras locales nuevas
        self.emisoras_repetidas = 0
        self.radios, self.antenas = [], []     # nombres nuevos
        self.catalogos_nuevos = {}             # tabla de catálogo -> nombres nuevos
        self.avisos, self.descartadas, self.dif_utc = [], [], []
        self.fm_corregidas = self.idiomas_corregidos = 0
        self.sin_fecha = self.sin_hora = 0
        self.aplicado, self.respaldo = False, None

    def hay_algo(self):
        return bool(self.registros or self.emisoras or self.radios or self.antenas)

    @staticmethod
    def _ubic(item):
        hoja, fila, texto = item
        return f"{hoja}{f' fila {fila}' if fila else ''}: {texto}"

    @staticmethod
    def _lista(titulo, items, formato):
        if not items:
            return []
        out = [titulo]
        out += [f"  • {formato(i)}" for i in items[:MAX_LISTA]]
        if len(items) > MAX_LISTA:
            out.append(f"  … y {len(items) - MAX_LISTA} más")
        return out + [""]

    def texto(self):
        L = []
        verbo = "importadas" if self.aplicado else "por importar"
        L.append("ESCUCHAS")
        for nombre, st in self.hojas.items():
            L.append(f"  {nombre:<12} {st['leidas']:>4} filas leídas → {st['nuevas']} nuevas, "
                     f"{st['repetidas']} ya existían")
        L.append(f"  Total {verbo}: {len(self.registros)}")
        L.append("")
        auto = []
        if self.fm_corregidas:
            auto.append(f"{self.fm_corregidas} frecuencias FM divididas por 10 (875 → 87.5 MHz)")
        if self.idiomas_corregidos:
            auto.append(f"{self.idiomas_corregidos} idiomas con ortografía corregida (Portuges → Portugués)")
        if self.registros:
            auto.append("hora UTC y fecha UTC calculadas desde la hora local (con cambio de horario)")
        if auto:
            L += ["CORRECCIONES AUTOMÁTICAS"] + [f"  • {a}" for a in auto] + [""]
        incompletos = []
        if self.sin_fecha:
            incompletos.append(f"{self.sin_fecha} filas sin fecha: se importan con la fecha vacía "
                               "(quedan al final de la lista; edítalas para completarlas)")
        if self.sin_hora:
            incompletos.append(f"{self.sin_hora} filas sin hora: se importan sin hora")
        if incompletos:
            L += ["DATOS INCOMPLETOS (no se pierden)"] + [f"  • {a}" for a in incompletos] + [""]
        L += self._lista("HORA UTC DISTINTA A LA DE LA PLANILLA (se usa la calculada)", self.dif_utc,
                         Informe._ubic)
        L += self._lista("AVISOS", self.avisos, Informe._ubic)
        L += self._lista("FILAS DESCARTADAS", self.descartadas, Informe._ubic)
        extra = []
        if self.emisoras or self.emisoras_repetidas:
            extra.append(f"Emisoras locales (hoja DESIGNACION LOCAL): {len(self.emisoras)} nuevas, "
                         f"{self.emisoras_repetidas} ya estaban")
        if self.radios:
            extra.append("Radios nuevas: " + ", ".join(self.radios))
        if self.antenas:
            extra.append("Antenas nuevas: " + ", ".join(self.antenas))
        for tabla, etiqueta in (("idiomas", "Idiomas nuevos"), ("tipos_recepcion", "Tipos nuevos"),
                                ("modos", "Modos nuevos")):
            if self.catalogos_nuevos.get(tabla):
                extra.append(f"{etiqueta}: " + ", ".join(self.catalogos_nuevos[tabla]))
        if extra:
            L += ["OTROS DATOS"] + [f"  • {e}" for e in extra] + [""]
        if self.respaldo:
            L.append(f"Respaldo de la base antes de importar: {Path(self.respaldo).name}")
        return "\n".join(L).rstrip() + "\n"

    def resumen(self):
        partes = [f"{len(self.registros)} escuchas importadas"]
        if self.emisoras:
            partes.append(f"{len(self.emisoras)} emisoras locales")
        if self.sin_fecha:
            partes.append(f"{self.sin_fecha} sin fecha (al final de la lista)")
        if self.descartadas:
            partes.append(f"{len(self.descartadas)} filas descartadas")
        txt = "; ".join(partes) + "."
        if self.respaldo:
            txt += f"\n\nRespaldo: {Path(self.respaldo).name}"
        return txt


# ══════════════════════════════════════════════════════════════════════════
#  4. IMPORTACIÓN
# ══════════════════════════════════════════════════════════════════════════

def _columnas(encabezado):
    cols = {}
    for i, h in enumerate(encabezado):
        campo = ALIAS.get(re.sub(r"[^a-z0-9]", "", normalizar(h))) if not _vacio(h) else None
        if campo and campo not in cols:
            cols[campo] = i
    return cols


def _registro(banda, cols, fila, n, hoja, inf):
    """Una fila de la planilla -> dict listo para la tabla escuchas (o None)."""
    def g(campo):
        i = cols.get(campo)
        return fila[i] if i is not None and i < len(fila) else None

    if all(_vacio(g(c)) for c in cols):
        return None
    try:
        khz, corregida = _frecuencia(g("frec"), banda)
    except ValueError as e:
        # restos de formato (una hora suelta, un "AM" por defecto) no merecen aviso
        if any(not _vacio(g(c)) for c in CAMPOS_CON_CONTENIDO):
            inf.descartadas.append((hoja, n, str(e)))
        return None
    inf.fm_corregidas += corregida

    def seguro(funcion, valor, etiqueta, defecto, *args):
        try:
            return funcion(valor, *args)
        except ValueError as e:
            inf.avisos.append((hoja, n, f"{etiqueta} ignorada ({e})"))
            return defecto

    f_loc = seguro(_fecha, g("fecha"), "fecha", "")
    h_loc = seguro(_hora, g("hora_local"), "hora local", "")
    h_utc_hoja = seguro(_hora, g("hora_utc"), "hora UTC", "", True)

    # fechas y horas: local y UTC
    if f_loc and h_loc:
        f_utc, h_utc = a_utc(f_loc, h_loc)
        if h_utc_hoja and h_utc_hoja != h_utc:
            inf.dif_utc.append((hoja, n, f"{h_loc} local → {h_utc} UTC calculada; la planilla dice {h_utc_hoja}"))
    elif f_loc:                    # fecha sin hora local
        if h_utc_hoja:
            f_utc, h_utc, f_loc, h_loc = f_loc, h_utc_hoja, "", ""
        else:
            f_utc, h_utc = f_loc, ""
    else:                          # sin fecha
        f_utc, h_utc = "", h_utc_hoja
    if not f_utc:
        inf.sin_fecha += 1
    if not h_utc and not h_loc:
        inf.sin_hora += 1

    sinpo = _texto(g("sinpo"))
    try:
        validar_sinpo(sinpo)
    except ValueError:
        inf.avisos.append((hoja, n, f"SINPO {sinpo!r} no es válido, se omite"))
        sinpo = ""
    k = seguro(_numero, g("k"), "K", None)
    if k is not None and not 0 <= k <= 9:
        inf.avisos.append((hoja, n, f"K={k:g} fuera de 0-9, se omite"))
        k = None
    idioma = _texto(g("idioma"))
    corregido = IDIOMAS.get(normalizar(idioma))
    if corregido and corregido != idioma:
        inf.idiomas_corregidos += 1
        idioma = corregido

    return {
        "fecha_utc": f_utc, "hora_utc": h_utc, "fecha_local": f_loc, "hora_local": h_loc,
        "banda": banda,
        "banda_m": (_texto(g("banda_m")) or banda_metros(khz)) if banda == "SW" else None,
        "frecuencia_khz": khz,
        "estacion": _texto(g("estacion")), "pais": _texto(g("pais")), "idioma": idioma,
        "sitio_tx": _texto(g("sitio_tx")), "tipo": _texto(g("tipo")), "modo": _texto(g("modo")),
        "sinpo": sinpo, "radio": _texto(g("radio")), "antena": _texto(g("antena")),
        "sfi": seguro(_numero, g("sfi"), "SFI", None), "k": k, "a": seguro(_numero, g("a"), "A", None),
        "rds": _si_no(g("rds")) if banda == "FM" else None,
        "qsl": _si_no(g("qsl")) if banda != "FM" else None,
        "notas": _texto(g("notas")),
    }


_RE_FREQ = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(khz|mhz)\s*$", re.I)
_RE_NOTA = re.compile(r"\[[^\]]*(?:\]|$)")   # pies de nota tipo "[m 26]" (o cortados: "Letelier[")


def _emisoras_locales(filas):
    """Busca pares 'frecuencia | estación' (ej. '940 kHz', 'Radio Valentín Letelier')."""
    res = []
    for _n, fila in filas:
        for i in range(len(fila) - 1):
            m = _RE_FREQ.match(fila[i]) if isinstance(fila[i], str) else None
            nombre = fila[i + 1]
            if m and isinstance(nombre, str) and _RE_NOTA.sub("", nombre).strip():
                x, unidad = float(m.group(1).replace(",", ".")), m.group(2).lower()
                res.append({
                    "banda": "MW" if unidad == "khz" else "FM",
                    "frecuencia_khz": x if unidad == "khz" else round(x * 1000, 3),
                    "estacion": _RE_NOTA.sub("", nombre).strip(), "ciudad": None, "pais": "Chile",
                })
    return res


def _lista_config(filas, titulo):
    """Valores bajo un encabezado de la hoja CONFIG (hasta la primera fila en blanco)."""
    for pos, (n, fila) in enumerate(filas):
        for col, v in enumerate(fila):
            if isinstance(v, str) and normalizar(v).strip() == titulo:
                nombres, previa = [], n
                for n2, f2 in filas[pos + 1:]:
                    if n2 != previa + 1:
                        break
                    previa = n2
                    if col < len(f2) and not _vacio(f2[col]):
                        nombres.append(_texto(f2[col]))
                return nombres
    return []


def importar_archivo(ruta, db, aplicar=False):
    """Lee la planilla y arma un Informe. Con aplicar=True además guarda en la base
    (haciendo antes un respaldo); con aplicar=False es solo una vista previa."""
    inf = Informe(ruta)
    hojas = leer_hojas(ruta)

    previas = {(r[0], r[1] or "", r[2], round(r[3], 3), r[4] or "") for r in db.con.execute(
        "SELECT fecha_utc, hora_utc, banda, frecuencia_khz, estacion FROM escuchas")}
    radios_usados, antenas_usadas = [], []

    for nombre, filas in hojas.items():
        clave = normalizar(nombre).strip()
        if clave in HOJAS_LOG and filas:
            banda = HOJAS_LOG[clave]
            cols = _columnas(filas[0][1])
            if "frec" not in cols:
                inf.avisos.append((nombre, filas[0][0], "no encuentro la columna de frecuencia, hoja omitida"))
                continue
            st = inf.hojas.setdefault(nombre, {"leidas": 0, "nuevas": 0, "repetidas": 0})
            for n, fila in filas[1:]:
                reg = _registro(banda, cols, fila, n, nombre, inf)
                if reg is None:
                    continue
                st["leidas"] += 1
                llave = (reg["fecha_utc"], reg["hora_utc"], banda, round(reg["frecuencia_khz"], 3), reg["estacion"])
                if llave in previas:
                    st["repetidas"] += 1
                    continue
                st["nuevas"] += 1
                inf.registros.append(reg)
                # También evita duplicados que aparezcan más adelante en esta misma planilla.
                previas.add(llave)
                radios_usados.append(reg["radio"])
                antenas_usadas.append(reg["antena"])
        elif clave == "log vhf" and filas:
            col_id = next((i for i, h in enumerate(filas[0][1]) if normalizar(_texto(h)) == "id"), None)
            con_datos = [n for n, f in filas[1:]
                         if any(not _vacio(v) for i, v in enumerate(f) if i != col_id)]
            if con_datos:
                inf.avisos.append((nombre, None, f"hay {len(con_datos)} filas con datos; no se importan "
                                   "(el compendio VHF es otra tabla)"))
        elif clave == "designacion local":
            existentes = {(r[0], round(r[1], 3)) for r in db.con.execute(
                "SELECT banda, frecuencia_khz FROM emisoras_locales")}
            vistas = set()
            for e in _emisoras_locales(filas):
                llave = (e["banda"], round(e["frecuencia_khz"], 3))
                if llave in existentes or llave in vistas:
                    inf.emisoras_repetidas += 1
                else:
                    vistas.add(llave)
                    inf.emisoras.append(e)
        elif clave == "config":
            radios_usados += _lista_config(filas, "radios")
            antenas_usadas += _lista_config(filas, "antenas")

    ya_radios, ya_antenas = set(db.nombres("radios")), set(db.nombres("antenas"))
    inf.radios = sorted({r for r in radios_usados if r and r not in ya_radios})
    inf.antenas = sorted({a for a in antenas_usadas if a and a not in ya_antenas})
    for campo, tabla in (("idioma", "idiomas"), ("tipo", "tipos_recepcion"), ("modo", "modos")):
        nuevos = sorted({r[campo] for r in inf.registros if r[campo]} - set(db.nombres(tabla)))
        if nuevos:
            inf.catalogos_nuevos[tabla] = nuevos

    if aplicar and inf.hay_algo():
        # El respaldo se crea antes de iniciar la transacción de escritura.
        inf.respaldo = db.respaldar()

        def insertar_muchos(con, tabla, filas):
            if not filas:
                return
            columnas = list(filas[0])
            sql = (f"INSERT INTO {tabla} ({', '.join(columnas)}) "
                   f"VALUES ({', '.join('?' for _ in columnas)})")
            con.executemany(sql, [tuple(f[c] for c in columnas) for f in filas])

        # Una sola transacción: si falla cualquier tabla o catálogo, no queda
        # ninguna parte de la importación aplicada.
        with db.con:
            insertar_muchos(db.con, "escuchas", inf.registros)
            insertar_muchos(db.con, "emisoras_locales", inf.emisoras)
            for tabla, nombres in (("radios", inf.radios), ("antenas", inf.antenas)):
                db.con.executemany(
                    f"INSERT OR IGNORE INTO {tabla} (nombre) VALUES (?)",
                    [(nombre,) for nombre in nombres],
                )
            for tabla, nombres in inf.catalogos_nuevos.items():
                db.con.executemany(
                    f"INSERT OR IGNORE INTO {tabla} (nombre) VALUES (?)",
                    [(nombre,) for nombre in nombres],
                )
        inf.aplicado = True
    return inf


def main(argv):
    # En Windows, al redirigir la salida (> informe.txt) Python usa cp1252 y fallan → y •
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    if len(argv) < 2:
        print(__doc__)
        return 1
    db = BaseDatos()
    informe = importar_archivo(argv[1], db, aplicar="--aplicar" in argv)
    print(informe.texto())
    if not informe.aplicado:
        print("(Vista previa: no se guardó nada. Agrega --aplicar para importar.)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
