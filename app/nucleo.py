#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Núcleo de RadioLog: constantes, validaciones, conversiones de hora y frecuencia,
y acceso a SQLite. No usa tkinter, así que lo pueden importar el importador, las
herramientas y las pruebas aunque el equipo no tenga Tk instalado.
"""

import json
import re
import sqlite3
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# ══════════════════════════════════════════════════════════════════════════
#  1. CONSTANTES
# ══════════════════════════════════════════════════════════════════════════

# La base de datos vive en la carpeta principal, junto al lanzador (no dentro de app/)
RAIZ = Path(__file__).resolve().parent.parent
DB_PATH = RAIZ / "radiolog.db"

# La hora local y sus reglas (incluido el horario de verano) se obtienen
# directamente del sistema operativo. No requiere instalar tzdata.

# Rango válido por banda: (mínimo, máximo, unidad en que se escribe)
RANGOS = {"MW": (500, 1800, "kHz"), "SW": (1800, 30000, "kHz"), "FM": (64, 110, "MHz")}

# Bandas de radiodifusión en onda corta (kHz). Aproximadas: edítalas a gusto.
BANDAS_SW = [
    ("120m", 2300, 2495), ("90m", 3200, 3400), ("75m", 3900, 4000),
    ("60m", 4750, 5060), ("49m", 5900, 6200), ("41m", 7200, 7450),
    ("31m", 9400, 9995), ("25m", 11600, 12100), ("22m", 13570, 13870),
    ("19m", 15100, 15800), ("16m", 17480, 17900), ("15m", 18900, 19020),
    ("13m", 21450, 21850), ("11m", 25670, 26100),
]

MODOS = ("AM", "FM", "USB", "LSB", "CW", "DRM")
TIPOS = ("Broadcast", "MW DX", "FM Local", "FM DX", "Utility", "Amateur", "Numbers", "DRM")
IDIOMAS_INICIALES = ("Alemán", "Árabe", "Chino", "Coreano", "Español", "Esperanto",
                     "Francés", "Inglés", "Italiano", "Japonés", "Portugués", "Ruso", "Turco")
# Modo y tipo que se proponen al elegir banda
DEFECTOS_BANDA = {"MW": ("AM", "MW DX"), "SW": ("AM", "Broadcast"), "FM": ("FM", "FM Local")}

MODOS_VHF = ("FM", "NFM", "AM", "DMR", "P25", "Digital")
# Cuadros de parámetros que aparecen al elegir un modo en Frecuencias (se editan en Catálogos)
PARAMETROS_MODO = {"DMR": "TG, CC, Slot", "P25": "NAC, TG"}
SERVICIOS_VHF = (
    "Bomberos", "Ambulancia / Emergencias", "Policía", "Marina",
    "Aeronáutico", "Radioaficionados", "Seguridad", "Municipal", "Otro",
)
TIPOS_VHF = ("Repetidor", "Simplex", "Dúplex", "Trunking")

RADIOS_INICIALES = ("Receptor portátil", "Receptor de sobremesa", "SDR", "Transceptor")
ANTENAS_INICIALES = ("Telescópica", "Hilo largo", "Dipolo", "Loop", "Vertical", "Activa")

VERSION_ESQUEMA = 4   # sube este número cuando cambie la estructura de la base

ESQUEMA = """
CREATE TABLE IF NOT EXISTS escuchas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_utc       TEXT NOT NULL,              -- AAAA-MM-DD
    hora_utc        TEXT NOT NULL,              -- HH:MM
    fecha_local     TEXT,
    hora_local      TEXT,
    banda           TEXT NOT NULL CHECK (banda IN ('MW', 'SW', 'FM')),
    banda_m         TEXT,                       -- 49m, 31m... (solo SW)
    frecuencia_khz  REAL NOT NULL,              -- siempre en kHz (FM: MHz x 1000)
    estacion        TEXT,
    pais            TEXT,
    idioma          TEXT,
    sitio_tx        TEXT,
    tipo            TEXT,
    modo            TEXT,
    sinpo           TEXT,
    radio           TEXT,
    antena          TEXT,
    sfi             REAL,
    k               REAL,
    a               REAL,
    rds             TEXT,
    qsl             TEXT,
    informe_enviado TEXT,                       -- fecha en que enviaste el informe de recepción
    qsl_fecha       TEXT,                       -- fecha en que llegó la QSL
    notas           TEXT
);
CREATE INDEX IF NOT EXISTS idx_escuchas_frec  ON escuchas (banda, frecuencia_khz);
CREATE INDEX IF NOT EXISTS idx_escuchas_fecha ON escuchas (fecha_utc, hora_utc);

CREATE TABLE IF NOT EXISTS frecuencias_vhf (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    frecuencia_mhz  REAL NOT NULL,
    modo            TEXT,
    tono            TEXT,
    servicio        TEXT NOT NULL,
    institucion     TEXT,
    ciudad          TEXT,
    tipo            TEXT,
    verificada      TEXT,
    fecha_verif     TEXT,
    parametros      TEXT,                       -- JSON: {"TG": "91", "CC": "1"}
    notas           TEXT
);

CREATE TABLE IF NOT EXISTS radios  (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS antenas (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS modos (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS idiomas (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS tipos_recepcion (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS servicios_vhf (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS tipos_vhf (nombre TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS modos_vhf (nombre TEXT PRIMARY KEY, parametros TEXT);

CREATE TABLE IF NOT EXISTS emisoras_locales (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    banda           TEXT,
    frecuencia_khz  REAL,
    estacion        TEXT,
    ciudad          TEXT,
    pais            TEXT DEFAULT 'Chile'
);

CREATE TABLE IF NOT EXISTS config (clave TEXT PRIMARY KEY, valor TEXT);

-- Horarios de emisoras (CSV de EiBi). Las horas son minutos desde las 00:00 UTC.
CREATE TABLE IF NOT EXISTS horarios (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    khz      REAL NOT NULL,
    inicio   INTEGER NOT NULL,
    fin      INTEGER NOT NULL,
    dias     TEXT, itu TEXT, estacion TEXT, idioma TEXT, objetivo TEXT,
    notas    TEXT, persist TEXT, desde TEXT, hasta TEXT,
    modo TEXT, sitio TEXT, potencia TEXT, azimut TEXT, fuente TEXT,
    buscar   TEXT      -- texto ya normalizado, para buscar rápido
);
CREATE INDEX IF NOT EXISTS idx_horarios_khz ON horarios (khz);
"""


# ══════════════════════════════════════════════════════════════════════════
#  2. LÓGICA (sin interfaz): tiempo, frecuencias, validación
# ══════════════════════════════════════════════════════════════════════════

def normalizar(texto):
    """Minúsculas y sin tildes, para búsquedas ('Rumanía' == 'rumania')."""
    s = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def fmt_num(v):
    """Número sin ceros sobrantes y sin perder decimales (11765.25 -> '11765.25').
    Ojo: f'{v:g}' corta a 6 cifras y alteraría frecuencias como esa al editarlas."""
    return f"{v:.10g}"


def validar_fecha(txt):
    try:
        return datetime.strptime(txt.strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError("Fecha inválida. Usa el formato AAAA-MM-DD (ej. 2026-12-02).") from None


def normalizar_hora(txt):
    """Acepta '23:05', '2305' o '5' (= 00:05) y devuelve 'HH:MM'."""
    t = txt.strip()
    try:
        if ":" in t:
            h, m = t.split(":", 1)
        else:
            if not t.isdigit() or len(t) > 4:
                raise ValueError
            t = t.zfill(4)
            h, m = t[:2], t[2:]
        h, m = int(h), int(m)
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError
    except ValueError:
        raise ValueError("Hora inválida. Usa HH:MM (ej. 23:05) o HHMM (ej. 2305).") from None
    return f"{h:02d}:{m:02d}"


def a_utc(fecha, hora):
    """Convierte una fecha/hora local del sistema operativo a UTC."""
    # astimezone() sin argumento interpreta la fecha ingenua como hora local
    # del sistema y aplica las reglas históricas de su zona horaria.
    dt = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M").astimezone()
    u = dt.astimezone(timezone.utc)
    return u.strftime("%Y-%m-%d"), u.strftime("%H:%M")


def a_local(fecha, hora):
    """Convierte una fecha/hora UTC a la hora local configurada en el sistema."""
    dt = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    loc = dt.astimezone()
    return loc.strftime("%Y-%m-%d"), loc.strftime("%H:%M")


def a_khz(txt, banda):
    """Texto escrito por el usuario -> kHz. MW/SW se escriben en kHz; FM en MHz."""
    try:
        v = float(txt.strip().replace(",", "."))
    except ValueError:
        raise ValueError("La frecuencia debe ser un número.") from None
    minimo, maximo, unidad = RANGOS[banda]
    if not minimo <= v <= maximo:
        msg = f"En {banda} la frecuencia debe estar entre {minimo} y {maximo} {unidad}."
        if banda == "FM" and v > maximo:
            msg += " ¿Escribiste 875 en vez de 87.5?"
        raise ValueError(msg)
    return round(v * 1000, 3) if banda == "FM" else v


def mostrar_frec(khz, banda):
    if banda == "FM":
        return f"{fmt_num(round(khz / 1000, 3))} MHz"
    return f"{fmt_num(khz)} kHz"


def frec_para_editar(khz, banda):
    return fmt_num(round(khz / 1000, 3)) if banda == "FM" else fmt_num(khz)


def fmt_mhz(v):
    """154.28 -> '154.280'; 460.5125 -> '460.5125'."""
    s = f"{v:.5f}".rstrip("0")
    decimales = len(s.split(".")[1])
    return s + "0" * max(0, 3 - decimales)


def banda_metros(khz):
    for nombre, lo, hi in BANDAS_SW:
        if lo <= khz <= hi:
            return nombre
    return ""


def validar_sinpo(txt):
    t = txt.strip()
    if t and not re.fullmatch(r"[1-5]{3}|[1-5]{5}", t):
        raise ValueError("SINPO inválido: usa 5 dígitos del 1 al 5 (ej. 45434), o 3 para SIO.")
    return t


def num_o_none(txt, nombre):
    t = txt.strip().replace(",", ".")
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número.") from None


def _t(v):
    """None -> '' ; cualquier otra cosa -> texto."""
    return "" if v is None else str(v)


def _g(v):
    return "" if v is None else fmt_num(v)


def hoy():
    return datetime.now().strftime("%Y-%m-%d")


def lista_parametros(texto):
    """'TG, CC; Slot' -> ['TG', 'CC', 'Slot'] (sin repetidos, hasta 8, de hasta 20 letras)."""
    vistos, salida = set(), []
    for parte in re.split(r"[,;]", str(texto or "")):
        parte = parte.strip()[:20]
        if parte and parte.lower() not in vistos:
            vistos.add(parte.lower())
            salida.append(parte)
    return salida[:8]


def leer_parametros(texto):
    """Lee el JSON guardado en frecuencias_vhf.parametros; devuelve siempre un dict."""
    try:
        datos = json.loads(texto) if texto else {}
    except (TypeError, ValueError):
        return {}
    return {str(k): str(v) for k, v in datos.items()} if isinstance(datos, dict) else {}


def fmt_parametros(texto):
    """'{"TG": "91", "CC": "1"}' -> 'TG 91 · CC 1'."""
    return " · ".join(f"{k} {v}" for k, v in leer_parametros(texto).items())


def clave_natural(texto):
    """Clave para ordenar una columna de la tabla: los números van como números ('9' antes
    que '10'; '98.1 MHz' y '6150 kHz' por su valor) y el texto sin tildes ni mayúsculas."""
    t = str(texto or "").strip()
    m = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)(?:\s*[kM]Hz)?", t)
    if m:
        return (0, float(m.group(1).replace(",", ".")), "")
    return (1, 0.0, normalizar(t))


def frec_libre(txt):
    """Frecuencia escrita en un filtro -> (kHz, tolerancia en kHz).
    Hasta 110 se entiende como MHz (FM); desde ahí, como kHz."""
    v = float(txt.strip().replace(",", "."))
    if v <= 110:
        return round(v * 1000, 3), 60.0
    return v, 1.0


def estado_qsl(fila):
    """'QSL recibida', 'Informe enviado' o '' según el seguimiento de la escucha."""
    if _t(fila["qsl"]) == "Sí" or _t(fila["qsl_fecha"]):
        return "QSL recibida"
    if _t(fila["informe_enviado"]):
        return "Informe enviado"
    return ""


# ══════════════════════════════════════════════════════════════════════════
#  3. BASE DE DATOS
# ══════════════════════════════════════════════════════════════════════════

class BaseDatos:
    """Acceso a SQLite. Los nombres de tabla y columna son constantes internas
    (nunca texto del usuario); los valores siempre van como parámetros (?)."""

    def __init__(self, ruta=DB_PATH):
        self.ruta = ruta
        self.con = sqlite3.connect(ruta)
        self.con.row_factory = sqlite3.Row
        version = self.con.execute("PRAGMA user_version").fetchone()[0]
        if version > VERSION_ESQUEMA:
            self.con.close()
            raise RuntimeError("Esta base de datos fue creada con una versión más nueva de RadioLog "
                               f"(estructura {version}; este programa conoce hasta la {VERSION_ESQUEMA}). "
                               "Actualiza RadioLog antes de abrirla.")
        self.con.executescript(ESQUEMA)
        self._migrar()
        self._sembrar("radios", RADIOS_INICIALES)
        self._sembrar("antenas", ANTENAS_INICIALES)
        self._sembrar("modos", MODOS)
        self._sembrar("idiomas", IDIOMAS_INICIALES)
        self._sembrar("tipos_recepcion", TIPOS)
        # Catálogos VHF: valores por defecto + los que ya estén usados en tus registros
        for tabla, base, columna in (("servicios_vhf", SERVICIOS_VHF, "servicio"),
                                     ("tipos_vhf", TIPOS_VHF, "tipo"),
                                     ("modos_vhf", MODOS_VHF, "modo")):
            usados = self.distintos("frecuencias_vhf", columna)
            self._sembrar(tabla, tuple(dict.fromkeys((*base, *usados))))
        # Parámetros de fábrica de DMR y P25 (solo si nunca los definiste: NULL, no vacío)
        for modo, parametros in PARAMETROS_MODO.items():
            self.con.execute("UPDATE modos_vhf SET parametros = ? WHERE nombre = ? AND parametros IS NULL",
                             (parametros, modo))
        self.con.commit()

    def _sembrar(self, tabla, nombres):
        if self.con.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0] == 0:
            self.con.executemany(f"INSERT INTO {tabla} (nombre) VALUES (?)", [(n,) for n in nombres])

    def _migrar(self):
        """Agrega a bases antiguas las columnas nuevas (no toca los datos que ya tienes)."""
        columnas = {r[1] for r in self.con.execute("PRAGMA table_info(escuchas)")}
        for nueva in ("informe_enviado", "qsl_fecha"):
            if nueva not in columnas:
                self.con.execute(f"ALTER TABLE escuchas ADD COLUMN {nueva} TEXT")
        for tabla in ("frecuencias_vhf", "modos_vhf"):
            columnas = {r[1] for r in self.con.execute(f"PRAGMA table_info({tabla})")}
            if "parametros" not in columnas:
                self.con.execute(f"ALTER TABLE {tabla} ADD COLUMN parametros TEXT")
        columnas = {r[1] for r in self.con.execute("PRAGMA table_info(horarios)")}
        for nueva in ("modo", "sitio", "potencia", "azimut", "fuente", "buscar"):
            if nueva not in columnas:
                self.con.execute(f"ALTER TABLE horarios ADD COLUMN {nueva} TEXT")
        self.con.execute(f"PRAGMA user_version = {VERSION_ESQUEMA}")

    def cerrar(self):
        self.con.close()

    def respaldar(self, prefijo="radiolog_respaldo"):
        """Copia la base completa a la carpeta respaldos/ y devuelve la ruta."""
        carpeta = Path(self.ruta).parent / "respaldos"
        carpeta.mkdir(exist_ok=True)
        ruta = carpeta / f"{prefijo}_{datetime.now():%Y%m%d_%H%M%S}.db"
        destino = sqlite3.connect(ruta)
        try:
            self.con.backup(destino)
        finally:
            destino.close()
        return ruta

    def respaldar_auto(self, cada_dias=7, conservar=10):
        """Respaldo automático (al cerrar el programa): crea uno nuevo si el último automático
        tiene más de `cada_dias` días o no hay ninguno, y conserva solo los `conservar` más
        recientes. No toca los respaldos manuales. Devuelve la ruta creada o None."""
        if str(self.ruta) == ":memory:" or not (self.contar("escuchas") or self.contar("frecuencias_vhf")):
            return None
        carpeta = Path(self.ruta).parent / "respaldos"
        previos = sorted(carpeta.glob("radiolog_auto_*.db")) if carpeta.exists() else []
        if previos and time.time() - previos[-1].stat().st_mtime < cada_dias * 86400:
            return None
        ruta = self.respaldar("radiolog_auto")
        for vieja in sorted(carpeta.glob("radiolog_auto_*.db"))[:-conservar]:
            vieja.unlink()
        return ruta

    def parametros_modo(self, modo):
        """Nombres de los cuadros de parámetros de un modo VHF (lista vacía si no tiene)."""
        fila = self.con.execute("SELECT parametros FROM modos_vhf WHERE nombre = ? COLLATE NOCASE",
                                (modo or "",)).fetchone()
        return lista_parametros(fila[0]) if fila and fila[0] else []

    def set_parametros_modo(self, modo, texto):
        self.con.execute("UPDATE modos_vhf SET parametros = ? WHERE nombre = ?",
                         (", ".join(lista_parametros(texto)), modo))
        self.con.commit()

    def get_config(self, clave, defecto=None):
        fila = self.con.execute("SELECT valor FROM config WHERE clave = ?", (clave,)).fetchone()
        return fila[0] if fila else defecto

    def set_config(self, clave, valor):
        self.con.execute("INSERT OR REPLACE INTO config (clave, valor) VALUES (?, ?)", (clave, valor))
        self.con.commit()

    def insertar_muchos(self, tabla, filas):
        """Inserta una lista de dicts (todos con las mismas claves) en una sola transacción."""
        if not filas:
            return
        cols = list(filas[0])
        sql = f"INSERT INTO {tabla} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
        with self.con:   # confirma todo o deshace todo
            self.con.executemany(sql, [tuple(f[c] for c in cols) for f in filas])

    # --- CRUD genérico ---
    def insertar(self, tabla, valores):
        cols = ", ".join(valores)
        marcas = ", ".join("?" for _ in valores)
        cur = self.con.execute(f"INSERT INTO {tabla} ({cols}) VALUES ({marcas})", tuple(valores.values()))
        self.con.commit()
        return cur.lastrowid

    def actualizar(self, tabla, id_, valores):
        sets = ", ".join(f"{c} = ?" for c in valores)
        self.con.execute(f"UPDATE {tabla} SET {sets} WHERE id = ?", (*valores.values(), id_))
        self.con.commit()

    def eliminar(self, tabla, id_):
        self.con.execute(f"DELETE FROM {tabla} WHERE id = ?", (id_,))
        self.con.commit()

    def obtener(self, tabla, id_):
        return self.con.execute(f"SELECT * FROM {tabla} WHERE id = ?", (id_,)).fetchone()

    def listar(self, tabla, orden, filtro_col=None, filtro_valor=None, limite=None):
        sql, params = f"SELECT * FROM {tabla}", []
        if filtro_col and filtro_valor:
            sql += f" WHERE {filtro_col} = ?"
            params.append(filtro_valor)
        sql += f" ORDER BY {orden}"
        if limite:
            sql += f" LIMIT {int(limite)}"
        return self.con.execute(sql, params).fetchall()

    def contar(self, tabla):
        return self.con.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]

    # --- listas de apoyo ---
    def nombres(self, tabla):
        return [r[0] for r in self.con.execute(f"SELECT nombre FROM {tabla} ORDER BY nombre")]

    def agregar_nombre(self, tabla, nombre):
        if nombre:
            self.con.execute(f"INSERT OR IGNORE INTO {tabla} (nombre) VALUES (?)", (nombre,))
            self.con.commit()

    def renombrar_nombre(self, tabla, anterior, nuevo):
        """Renombra un elemento del catálogo sin alterar los registros históricos."""
        nuevo = nuevo.strip()
        if not nuevo:
            raise ValueError("El nombre no puede quedar vacío.")
        if self.con.execute(f"SELECT 1 FROM {tabla} WHERE nombre = ?", (nuevo,)).fetchone():
            raise ValueError("Ya existe un elemento con ese nombre.")
        self.con.execute(f"UPDATE {tabla} SET nombre = ? WHERE nombre = ?", (nuevo, anterior))
        self.con.commit()

    def eliminar_nombre(self, tabla, nombre):
        """Elimina solo la opción del catálogo; no modifica escuchas anteriores."""
        self.con.execute(f"DELETE FROM {tabla} WHERE nombre = ?", (nombre,))
        self.con.commit()

    def usos(self, tabla, columna, valor):
        """Cuántos registros de `tabla` tienen `valor` en `columna`."""
        return self.con.execute(f"SELECT COUNT(*) FROM {tabla} WHERE {columna} = ?",
                                (valor,)).fetchone()[0]

    def reemplazar_valor(self, tabla, columna, anterior, nuevo):
        """Cambia `anterior` por `nuevo` en todos los registros; devuelve cuántos tocó."""
        cur = self.con.execute(f"UPDATE {tabla} SET {columna} = ? WHERE {columna} = ?",
                               (nuevo, anterior))
        self.con.commit()
        return cur.rowcount

    def distintos(self, tabla, columna):
        sql = (f"SELECT DISTINCT {columna} FROM {tabla} "
               f"WHERE {columna} IS NOT NULL AND {columna} <> '' ORDER BY {columna}")
        return [r[0] for r in self.con.execute(sql)]

    # --- autocompletar estación al escribir la frecuencia ---
    def sugerir_estacion(self, banda, khz):
        """Última escucha en esa frecuencia; si no hay, la lista de emisoras locales."""
        fila = self.con.execute(
            "SELECT estacion, pais, idioma, sitio_tx FROM escuchas "
            "WHERE banda = ? AND ABS(frecuencia_khz - ?) < 0.01 AND COALESCE(estacion, '') <> '' "
            "ORDER BY fecha_utc DESC, hora_utc DESC LIMIT 1",
            (banda, khz),
        ).fetchone()
        if fila:
            return dict(fila)
        fila = self.con.execute(
            "SELECT estacion, pais, ciudad FROM emisoras_locales "
            "WHERE banda = ? AND ABS(frecuencia_khz - ?) < 0.01 LIMIT 1",
            (banda, khz),
        ).fetchone()
        if fila:
            return {"estacion": fila["estacion"], "pais": fila["pais"], "sitio_tx": fila["ciudad"]}
        return None
