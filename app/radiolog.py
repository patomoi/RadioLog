#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RadioLog — registro de escuchas (MW / SW / FM) y catálogo de frecuencias.

Python + SQLite + Tkinter, sin dependencias externas.
  - Linux (Arch/EndeavourOS): sudo pacman -S tk
  - Windows: viene con Python; la hora local se obtiene de la configuración del sistema operativo

Uso:  doble clic en radiolog.pyw (Windows)   |   python3 radiolog.pyw (Linux)

Estructura de la carpeta:
  radiolog.pyw          lanzador (lo único que se abre)
  radiolog.db           tu base de datos (se crea sola)
  respaldos/            copias de seguridad
  app/
    __init__.py         nombre y versión del programa
    radiolog.py         este archivo: interfaz y base de datos
    herramientas.py     horarios EiBi, informes de recepción, exportaciones y estadísticas
    importador.py       importación desde Excel / ODS
    ayuda.py            texto de la guía de uso
"""

if __package__ in (None, ""):
    raise SystemExit("Abre RadioLog con radiolog.pyw (en la carpeta principal), no con este archivo.")

import json
import platform
import re
import sqlite3
import sys
import tkinter as tk
import tkinter.font as tkfont
import traceback
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import APP_AUTOR, APP_NOMBRE, APP_VERSION, ayuda, herramientas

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

MODOS = ("AM", "FM", "USB", "LSB", "CW", "DRM", "DMR")
TIPOS = ("Broadcast", "MW DX", "FM Local", "FM DX", "Utility", "Amateur", "Numbers", "DRM")
IDIOMAS_INICIALES = ("Alemán", "Árabe", "Chino", "Coreano", "Español", "Esperanto",
                     "Francés", "Inglés", "Italiano", "Japonés", "Portugués", "Ruso", "Turco")
# Modo y tipo que se proponen al elegir banda
DEFECTOS_BANDA = {"MW": ("AM", "MW DX"), "SW": ("AM", "Broadcast"), "FM": ("FM", "FM Local")}

MODOS_VHF = ("FM", "NFM", "AM", "DMR", "P25", "Digital")
# Cuadros de parámetros que aparecen al elegir un modo en Frecuencias (se editan en Catálogos)
PARAMETROS_MODO = {"DMR": "TG, CC, Slot", "P25": "NAC, TG"}
SERVICIOS_VHF = (
    "Bomberos", "Ambulancia / SAMU", "Carabineros", "PDI", "Marina",
    "Aeronáutico", "Radioaficionados", "Seguridad", "Municipal", "Otro",
)
TIPOS_VHF = ("Repetidor", "Simplex", "Dúplex", "Trunking")

RADIOS_INICIALES = ("PL-660", "PL-330", "MiniATS", "ATS20", "RTL-SDR", "SDRPlay", "UVK5")
ANTENAS_INICIALES = ("MLA-30", "Telescópica", "Hilo largo", "YouLoop", "V Externa", "V ⅝ Dual", "Dipolo")

TODOS = "(todos)"

# Colores (el oscuro reutiliza la paleta de tu versión web)
PALETA_OSCURA = dict(
    fondo="#121212", panel="#1e1e1e", campo="#2a2a2a", boton="#333333", borde="#3a3a3a",
    texto="#f1f1f1", tenue="#bbbbbb", acento="#2979ff", acento_osc="#1565c0",
    encabezado="#2b2b2b", conv="#7fb2ff", aviso="#ffd180",
)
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
    notas    TEXT, persist TEXT, desde TEXT, hasta TEXT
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
        return f"{round(khz / 1000, 3):g} MHz"
    return f"{khz:g} kHz"


def frec_para_editar(khz, banda):
    return f"{round(khz / 1000, 3):g}" if banda == "FM" else f"{khz:g}"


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
    return "" if v is None else f"{v:g}"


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

    def cerrar(self):
        self.con.close()

    def respaldar(self):
        """Copia la base completa a la carpeta respaldos/ y devuelve la ruta."""
        carpeta = Path(self.ruta).parent / "respaldos"
        carpeta.mkdir(exist_ok=True)
        ruta = carpeta / f"radiolog_respaldo_{datetime.now():%Y%m%d_%H%M%S}.db"
        destino = sqlite3.connect(ruta)
        try:
            self.con.backup(destino)
        finally:
            destino.close()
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


# ══════════════════════════════════════════════════════════════════════════
#  4. INTERFAZ
# ══════════════════════════════════════════════════════════════════════════

def colorear_popdown(combo, p):
    """La lista desplegable de un Combobox es una ventana aparte: hay que pintarla a mano."""
    try:
        popdown = combo.tk.call("ttk::combobox::PopdownWindow", str(combo))
        combo.tk.call(f"{popdown}.f.l", "configure",
                      "-background", p["campo"], "-foreground", p["texto"],
                      "-selectbackground", p["acento"], "-selectforeground", "#ffffff")
    except tk.TclError:
        pass


def fuente(tam=None, peso="normal", fija=False):
    """Fuente real del sistema (Windows: Segoe UI / Consolas; Linux: la de tu tema).
    'TkDefaultFont' y 'TkFixedFont' son nombres de fuente, no familias: dentro de una
    tupla ("TkDefaultFont", 18) Tk no los reconoce, así que se resuelve la familia aquí."""
    base = tkfont.nametofont("TkFixedFont" if fija else "TkDefaultFont")
    return (base.actual("family"), tam or abs(base.actual("size")), peso)


def aplicar_tema(raiz):
    """Configura la interfaz con la paleta oscura única de RadioLog."""
    p = PALETA_OSCURA
    e = ttk.Style(raiz)
    try:
        e.theme_use("clam")
    except tk.TclError:
        pass
    raiz.configure(background=p["fondo"])
    # Widgets clásicos de Tk (no ttk): cuadros de texto, listas, menús, diálogos de
    # simpledialog/messagebox y la lista desplegable de TODOS los Combobox, incluso los
    # que se creen después. La base de opciones se aplica sola a cada widget nuevo.
    for patron, valor in (
        ("*Toplevel.background", p["fondo"]),
        ("*Dialog.background", p["fondo"]),
        ("*Frame.background", p["fondo"]),
        ("*Label.background", p["fondo"]), ("*Label.foreground", p["texto"]),
        ("*Button.background", p["boton"]), ("*Button.foreground", p["texto"]),
        ("*Button.activeBackground", p["acento"]), ("*Button.activeForeground", "#ffffff"),
        ("*Entry.background", p["campo"]), ("*Entry.foreground", p["texto"]),
        ("*Entry.insertBackground", p["texto"]),
        ("*Entry.selectBackground", p["acento"]), ("*Entry.selectForeground", "#ffffff"),
        ("*Text.background", p["campo"]), ("*Text.foreground", p["texto"]),
        ("*Text.insertBackground", p["texto"]),
        ("*Text.selectBackground", p["acento"]), ("*Text.selectForeground", "#ffffff"),
        ("*Listbox.background", p["campo"]), ("*Listbox.foreground", p["texto"]),
        ("*Listbox.selectBackground", p["acento"]), ("*Listbox.selectForeground", "#ffffff"),
        ("*TCombobox*Listbox.background", p["campo"]), ("*TCombobox*Listbox.foreground", p["texto"]),
        ("*TCombobox*Listbox.selectBackground", p["acento"]),
        ("*TCombobox*Listbox.selectForeground", "#ffffff"),
        ("*Menu.background", p["panel"]), ("*Menu.foreground", p["texto"]),
        ("*Menu.activeBackground", p["acento"]), ("*Menu.activeForeground", "#ffffff"),
    ):
        raiz.option_add(patron, valor)
    e.configure(".", background=p["fondo"], foreground=p["texto"], fieldbackground=p["campo"],
                bordercolor=p["borde"], lightcolor=p["borde"], darkcolor=p["borde"],
                troughcolor=p["panel"], focuscolor=p["acento"], insertcolor=p["texto"])
    e.map(".", foreground=[("disabled", p["tenue"])])
    e.configure("TLabelframe", background=p["fondo"], bordercolor=p["borde"])
    e.configure("TLabelframe.Label", background=p["fondo"], foreground=p["tenue"])
    e.configure("TButton", background=p["boton"], foreground=p["texto"], padding=(10, 5))
    e.map("TButton", background=[("pressed", p["acento_osc"]), ("active", p["acento"])],
          foreground=[("active", "#ffffff"), ("pressed", "#ffffff")])
    e.configure("TEntry", fieldbackground=p["campo"], foreground=p["texto"], insertcolor=p["texto"])
    e.configure("TCombobox", fieldbackground=p["campo"], background=p["boton"], foreground=p["texto"],
                arrowcolor=p["texto"], selectbackground=p["campo"], selectforeground=p["texto"])
    e.map("TCombobox", fieldbackground=[("readonly", p["campo"])],
          foreground=[("readonly", p["texto"])],
          selectbackground=[("readonly", p["campo"])], selectforeground=[("readonly", p["texto"])])
    e.configure("Treeview", background=p["panel"], fieldbackground=p["panel"], foreground=p["texto"], rowheight=24)
    e.map("Treeview", background=[("selected", p["acento"])], foreground=[("selected", "#ffffff")])
    e.configure("Treeview.Heading", background=p["encabezado"], foreground=p["texto"], relief="flat")
    e.map("Treeview.Heading", background=[("active", p["boton"])])
    e.configure("TNotebook", background=p["fondo"], bordercolor=p["borde"])
    e.configure("TNotebook.Tab", background=p["panel"], foreground=p["tenue"], padding=(14, 6))
    e.map("TNotebook.Tab", background=[("selected", p["acento"])], foreground=[("selected", "#ffffff")])
    e.configure("TScrollbar", background=p["boton"], troughcolor=p["panel"], arrowcolor=p["texto"])
    e.map("TScrollbar", background=[("active", p["acento"])])
    e.configure("Conv.TLabel", foreground=p["conv"])
    e.configure("Aviso.TLabel", foreground=p["aviso"])
    return p


class DialogoCatalogos(tk.Toplevel):
    """Administración centralizada de modos, receptores y antenas."""
    # nombre en pantalla -> (tabla del catálogo, etiqueta, tabla de registros, columna)
    CATALOGOS = {
        "Modos (MW/SW/FM)": ("modos", "modo", "escuchas", "modo"),
        "Idiomas": ("idiomas", "idioma", "escuchas", "idioma"),
        "Tipos de recepción": ("tipos_recepcion", "tipo de recepción", "escuchas", "tipo"),
        "Receptores": ("radios", "receptor", "escuchas", "radio"),
        "Antenas": ("antenas", "antena", "escuchas", "antena"),
        "Servicios VHF": ("servicios_vhf", "servicio", "frecuencias_vhf", "servicio"),
        "Tipos VHF": ("tipos_vhf", "tipo de frecuencia", "frecuencias_vhf", "tipo"),
        "Modos VHF": ("modos_vhf", "modo", "frecuencias_vhf", "modo"),
    }

    def __init__(self, padre, db, al_cambiar, tabla_inicial=None):
        super().__init__(padre)
        self.db, self.al_cambiar = db, al_cambiar
        self.title("Administrar catálogos")
        self.geometry("520x390")
        self.configure(background=padre.paleta["fondo"])
        self.transient(padre)
        marco = ttk.Frame(self, padding=12)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Catálogo:").pack(anchor="w")
        inicial = next((k for k, v in self.CATALOGOS.items() if v[0] == tabla_inicial),
                       next(iter(self.CATALOGOS)))
        self.tipo = tk.StringVar(value=inicial)
        self.combo = ttk.Combobox(marco, textvariable=self.tipo,
                                  values=tuple(self.CATALOGOS), state="readonly")
        self.combo.pack(fill="x", pady=(2, 8))
        self.combo.bind("<<ComboboxSelected>>", lambda _e: self.cargar())
        self.lista = tk.Listbox(
            marco, height=12, exportselection=False,
            background=padre.paleta["campo"], foreground=padre.paleta["texto"],
            selectbackground=padre.paleta["acento"], selectforeground="#ffffff",
            highlightthickness=1, highlightbackground=padre.paleta["borde"],
        )
        self.lista.pack(fill="both", expand=True)
        self.lista.bind("<Double-Button-1>", lambda _e: self.renombrar())
        botones = ttk.Frame(marco)
        botones.pack(fill="x", pady=(8, 0))
        ttk.Button(botones, text="Agregar", command=self.agregar).pack(side="left")
        ttk.Button(botones, text="Renombrar", command=self.renombrar).pack(side="left", padx=6)
        ttk.Button(botones, text="Eliminar", command=self.eliminar).pack(side="left")
        self.btn_params = ttk.Button(botones, text="Parámetros…", command=self.editar_parametros)
        self.btn_params.pack(side="left", padx=6)
        ttk.Button(botones, text="Cerrar", command=self.destroy).pack(side="right")
        self.lbl_params = ttk.Label(marco, text="", style="Conv.TLabel", wraplength=480)
        self.lbl_params.pack(fill="x", pady=(8, 0))
        self.lista.bind("<<ListboxSelect>>", lambda _e: self._estado_params())
        self.cargar()
        try:                      # en Linux grab_set falla si la ventana aún no se dibujó
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _tabla(self):
        return self.CATALOGOS[self.tipo.get()][0]

    def _registros(self):
        """(tabla, columna) donde las escuchas / frecuencias guardan este dato."""
        return self.CATALOGOS[self.tipo.get()][2:4]

    def cargar(self):
        self.lista.delete(0, "end")
        for nombre in self.db.nombres(self._tabla()):
            self.lista.insert("end", nombre)
        self._estado_params()

    def _estado_params(self):
        """El botón «Parámetros…» solo sirve en Modos VHF; ahí se muestran los del modo elegido."""
        es_modos = self._tabla() == "modos_vhf"
        self.btn_params.state(["!disabled"] if es_modos else ["disabled"])
        modo = self._seleccion()
        if es_modos and modo:
            lista = self.db.parametros_modo(modo)
            self.lbl_params.config(text=f"Cuadros de {modo}: " + (", ".join(lista) if lista else "ninguno"))
        else:
            self.lbl_params.config(text="")

    def _pedir_parametros(self, modo):
        texto = simpledialog.askstring(
            f"Parámetros de {modo}",
            "Nombres de los cuadros que aparecen al elegir este modo,\n"
            "separados por coma (ej.: TG, CC, Slot).\n"
            "Déjalo vacío si no necesita ninguno.",
            initialvalue=", ".join(self.db.parametros_modo(modo)), parent=self)
        if texto is None:
            return
        self.db.set_parametros_modo(modo, texto)
        self._estado_params()
        self.al_cambiar()

    def editar_parametros(self):
        modo = self._seleccion()
        if self._tabla() != "modos_vhf" or not modo:
            messagebox.showinfo("Parámetros", "Elige un modo de la lista «Modos VHF».", parent=self)
            return
        self._pedir_parametros(modo)

    def _seleccion(self):
        sel = self.lista.curselection()
        return self.lista.get(sel[0]) if sel else None

    def agregar(self):
        etiqueta = self.CATALOGOS[self.tipo.get()][1]
        nombre = simpledialog.askstring("Agregar", f"Nombre del {etiqueta}:", parent=self)
        if nombre is None:
            return
        nombre = nombre.strip()
        if not nombre:
            return
        self.db.agregar_nombre(self._tabla(), nombre)
        self.cargar()
        self.al_cambiar()
        if self._tabla() == "modos_vhf":      # un modo nuevo: preguntar de inmediato sus cuadros
            self._pedir_parametros(nombre)

    def renombrar(self):
        anterior = self._seleccion()
        if not anterior:
            messagebox.showinfo("Renombrar", "Selecciona un elemento.", parent=self)
            return
        nuevo = simpledialog.askstring("Renombrar", "Nuevo nombre:", initialvalue=anterior, parent=self)
        if nuevo is None or not nuevo.strip() or nuevo.strip() == anterior:
            return
        nuevo = nuevo.strip()
        try:
            self.db.renombrar_nombre(self._tabla(), anterior, nuevo)
        except ValueError as e:
            messagebox.showerror("No se pudo renombrar", str(e), parent=self)
            return
        tabla_reg, columna = self._registros()
        n = self.db.usos(tabla_reg, columna, anterior)
        if n and messagebox.askyesno(
                "Actualizar registros",
                f"{n} registro(s) usan {anterior!r}.\n¿Cambiarlos también a {nuevo!r}?\n\n"
                "Si respondes que no, esos registros conservan el nombre anterior.", parent=self):
            self.db.reemplazar_valor(tabla_reg, columna, anterior, nuevo)
        self.cargar()
        self.al_cambiar()

    def eliminar(self):
        nombre = self._seleccion()
        if not nombre:
            messagebox.showinfo("Eliminar", "Selecciona un elemento.", parent=self)
            return
        tabla_reg, columna = self._registros()
        n = self.db.usos(tabla_reg, columna, nombre)
        aviso = (f"\n{n} registro(s) lo usan y no se modificarán." if n
                 else "\nNingún registro lo usa.")
        if not messagebox.askyesno("Eliminar elemento",
                                   f"¿Eliminar {nombre!r} del catálogo?{aviso}", parent=self):
            return
        self.db.eliminar_nombre(self._tabla(), nombre)
        self.cargar()
        self.al_cambiar()


class PestanaCRUD(ttk.Frame):
    """Pestaña genérica: formulario + botones + búsqueda + tabla.
    Las subclases definen los campos y las reglas de validación."""

    TABLA = ""
    ORDEN = "id DESC"
    COLUMNAS_FORM = 5
    PERSISTENTES = ()      # campos que se conservan al guardar (útil en una sesión de escucha)
    FOCO = None            # campo que recibe el cursor tras guardar
    CAMPOS = ()            # (clave, etiqueta, tipo, opciones, ancho)   tipo: entry | combo | texto
    COLUMNAS = ()          # (clave, encabezado, ancho)
    FILTRO = None          # (columna_db, etiqueta)
    CATALOGOS_COMBO = {}   # campo del formulario -> tabla de catálogo (se administra desde el botón …)
    SUGERENCIAS = {}       # campo -> (tabla, columna): al escribir se ofrecen los valores ya usados
    LIMITE = None          # si es un número, la tabla muestra solo los últimos N registros
    CON_BUSQUEDA = True    # False: sin buscador ni filtro encima de la tabla

    def __init__(self, padre, db):
        super().__init__(padre, padding=8)
        self.db = db
        self.editando = None
        self.w = {}
        self.etiquetas = {}
        self.sugeridos = {}
        self.orden_col, self.orden_desc = None, False
        self._construir_form()
        self._construir_barra()
        self._construir_busqueda()
        self._construir_tabla()
        self.despues_de_construir()
        self.refrescar()

    # --- construcción ---
    def _construir_form(self):
        marco = ttk.LabelFrame(self, text="Nuevo registro", padding=8)
        marco.pack(fill="x")
        self.marco_form = marco
        fila = col = 0
        for clave, etiqueta, tipo, opciones, ancho in self.CAMPOS:
            if tipo == "texto":
                if col:
                    fila += 1
                    col = 0
                celda = ttk.Frame(marco)
                celda.grid(row=fila, column=0, columnspan=self.COLUMNAS_FORM, sticky="ew", pady=(6, 0))
                self.etiquetas[clave] = ttk.Label(celda, text=etiqueta)
                self.etiquetas[clave].pack(anchor="w")
                w = tk.Text(celda, height=3, width=60, wrap="word")
                w.pack(fill="x")
                fila += 1
            else:
                celda = ttk.Frame(marco)
                celda.grid(row=fila, column=col, sticky="w", padx=(0, 10), pady=(4, 0))
                self.etiquetas[clave] = ttk.Label(celda, text=etiqueta)
                self.etiquetas[clave].pack(anchor="w")
                if tipo == "combo":
                    tabla = self.CATALOGOS_COMBO.get(clave)
                    valores = self.db.nombres(tabla) if tabla else list(opciones or ())
                    w = ttk.Combobox(celda, values=valores, width=ancho)
                    w.pack(side="left", anchor="w")
                    if tabla:     # "…" abre el administrador: agregar, renombrar y eliminar
                        ttk.Button(celda, text="…", width=2,
                                   command=lambda c=clave: self.abrir_catalogo(c)).pack(side="left", padx=(3, 0))
                elif clave in self.SUGERENCIAS:
                    w = ttk.Combobox(celda, width=ancho)
                    w.pack(anchor="w")
                    w.bind("<KeyRelease>", lambda e, c=clave: self._filtrar_sugerencias(c, e))
                else:
                    w = ttk.Entry(celda, width=ancho)
                    w.pack(anchor="w")
                col += 1
                if col >= self.COLUMNAS_FORM:
                    col = 0
                    fila += 1
            self.w[clave] = w

    def abrir_catalogo(self, clave):
        """Abre el administrador de catálogos directamente en la lista de este desplegable."""
        self.winfo_toplevel().administrar_catalogos(self.CATALOGOS_COMBO[clave])

    def _filtrar_sugerencias(self, clave, evento):
        """Al escribir, la lista desplegable muestra solo los valores que coinciden."""
        if evento.keysym in ("Up", "Down", "Left", "Right", "Return", "Tab", "Escape",
                             "Shift_L", "Shift_R", "Control_L", "Control_R"):
            return
        texto = normalizar(self.w[clave].get())
        todas = self.sugeridos.get(clave, [])
        self.w[clave]["values"] = ([v for v in todas if texto in normalizar(v)] if texto else todas)[:300]

    def mostrar_aviso(self, texto):
        self.lbl_aviso.config(text=texto)

    def _construir_barra(self):
        self.barra = ttk.Frame(self)
        self.barra.pack(fill="x", pady=8)
        self.btn_guardar = ttk.Button(self.barra, text="Guardar", command=self.guardar)
        self.btn_guardar.pack(side="left", padx=(0, 6))
        ttk.Button(self.barra, text="Limpiar", command=self.limpiar).pack(side="left", padx=(0, 6))
        ttk.Button(self.barra, text="Eliminar seleccionado", command=self.eliminar).pack(side="left", padx=(0, 6))
        self.lbl_aviso = ttk.Label(self, text="", style="Aviso.TLabel")
        self.lbl_aviso.pack(fill="x", pady=(0, 4))

    def _construir_busqueda(self):
        fila = ttk.Frame(self)
        fila.pack(fill="x")
        if not self.CON_BUSQUEDA:
            self.var_busqueda = tk.StringVar()
            self.cb_filtro = None
            self.lbl_contador = ttk.Label(fila, text="")
            self.lbl_contador.pack(side="left")
            return
        ttk.Label(fila, text="Buscar:").pack(side="left")
        self.var_busqueda = tk.StringVar()
        self.var_busqueda.trace_add("write", lambda *_: self.refrescar())
        ttk.Entry(fila, textvariable=self.var_busqueda, width=30).pack(side="left", padx=6)
        self.cb_filtro = None
        if self.FILTRO:
            ttk.Label(fila, text=f"{self.FILTRO[1]}:").pack(side="left", padx=(12, 0))
            self.var_filtro = tk.StringVar(value=TODOS)
            self.cb_filtro = ttk.Combobox(fila, textvariable=self.var_filtro, state="readonly", width=18)
            self.cb_filtro["values"] = [TODOS] + list(self.opciones_filtro())
            self.cb_filtro.pack(side="left", padx=6)
            self.cb_filtro.bind("<<ComboboxSelected>>", lambda _e: self.refrescar())
        self.lbl_contador = ttk.Label(fila, text="")
        self.lbl_contador.pack(side="right")

    def _construir_tabla(self):
        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True, pady=(6, 0))
        claves = [c[0] for c in self.COLUMNAS]
        self.tree = ttk.Treeview(marco, columns=claves, show="headings", selectmode="browse")
        self.encabezados = {c[0]: c[1] for c in self.COLUMNAS}
        for clave, encabezado, ancho in self.COLUMNAS:
            self.tree.heading(clave, text=encabezado, command=lambda c=clave: self.ordenar_por(c))
            self.tree.column(clave, width=ancho, anchor="w")
        sb = ttk.Scrollbar(marco, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self.cargar_seleccion())
        self.tree.bind("<Delete>", lambda _e: self.eliminar())

    def ordenar_por(self, clave):
        """Clic en un encabezado: ordena por esa columna; otro clic invierte el orden."""
        self.orden_desc = (not self.orden_desc) if self.orden_col == clave else False
        self.orden_col = clave
        self.refrescar()

    def aplicar_colores(self, p):
        """Pinta lo que ttk no pinta solo: cuadros de texto largos y listas desplegables."""
        for w in self.w.values():
            if isinstance(w, tk.Text):
                w.configure(background=p["campo"], foreground=p["texto"], insertbackground=p["texto"],
                            relief="flat", highlightthickness=1,
                            highlightbackground=p["borde"], highlightcolor=p["acento"])
            elif isinstance(w, ttk.Combobox):
                colorear_popdown(w, p)
        if self.cb_filtro is not None:
            colorear_popdown(self.cb_filtro, p)

    # --- leer / escribir campos ---
    def _leer(self, clave):
        w = self.w[clave]
        if isinstance(w, tk.Text):
            return w.get("1.0", "end").strip()
        return w.get().strip()

    def _escribir(self, clave, valor):
        w = self.w[clave]
        valor = _t(valor)
        if isinstance(w, tk.Text):
            w.delete("1.0", "end")
            w.insert("1.0", valor)
        elif isinstance(w, ttk.Combobox):
            w.set(valor)
        else:
            w.delete(0, "end")
            w.insert(0, valor)

    # --- acciones ---
    def refrescar(self):
        if self.cb_filtro is not None:
            self.cb_filtro["values"] = [TODOS] + list(self.opciones_filtro())
            filtro = self.var_filtro.get()
            filtro = None if filtro == TODOS else filtro
        else:
            filtro = None
        filas = self.db.listar(self.TABLA, self.ORDEN, self.FILTRO[0] if self.FILTRO else None,
                               filtro, self.LIMITE)
        texto = normalizar(self.var_busqueda.get())
        registros = []
        for fila in filas:
            valores = self.valores_tabla(fila)
            if texto and texto not in normalizar(" ".join(valores)):
                continue
            registros.append((fila["id"], valores))
        if self.orden_col is not None:
            i = [c[0] for c in self.COLUMNAS].index(self.orden_col)
            registros.sort(key=lambda r: clave_natural(r[1][i]), reverse=self.orden_desc)
        self.tree.delete(*self.tree.get_children())
        for id_, valores in registros:
            self.tree.insert("", "end", iid=str(id_), values=valores)
        for clave, encabezado in self.encabezados.items():
            flecha = (" ▼" if self.orden_desc else " ▲") if clave == self.orden_col else ""
            self.tree.heading(clave, text=encabezado + flecha)
        if self.LIMITE:
            self.lbl_contador.config(
                text=f"Últimos {len(registros)} de {self.db.contar(self.TABLA)} registros guardados")
        else:
            self.lbl_contador.config(text=f"{len(registros)} de {len(filas)} registros")
        self.al_refrescar()

    def guardar(self):
        try:
            valores = self.valores_desde_form()
        except ValueError as e:
            messagebox.showerror("Revisa los datos", str(e), parent=self)
            return
        if self.editando is None:
            aviso = self.antes_de_guardar(valores)
            self.db.insertar(self.TABLA, valores)
        else:
            aviso = "Cambios guardados."
            self.db.actualizar(self.TABLA, self.editando, valores)
        self.despues_de_guardar(valores)
        self.limpiar()
        self.refrescar()
        self.mostrar_aviso(aviso or "Guardado.")

    def limpiar(self):
        estaba_editando = self.editando is not None
        self.editando = None
        self.btn_guardar.config(text="Guardar")
        self.marco_form.config(text="Nuevo registro")
        for clave in self.w:
            if estaba_editando or clave not in self.PERSISTENTES:
                self._escribir(clave, "")
        self.tree.selection_remove(self.tree.selection())
        self.poner_defaults()
        if self.FOCO:
            self.w[self.FOCO].focus_set()

    def cargar_seleccion(self):
        sel = self.tree.selection()
        if sel:
            self.cargar_por_id(int(sel[0]))

    def cargar_por_id(self, id_):
        """Carga un registro en el formulario para editarlo."""
        fila = self.db.obtener(self.TABLA, id_)
        if fila is None:
            return
        self.editando = fila["id"]
        self.marco_form.config(text=f"Editando registro #{fila['id']}  (doble clic en la tabla para cargar otro)")
        self.btn_guardar.config(text="Guardar cambios")
        self.form_desde_fila(fila)

    def eliminar(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Eliminar", "Selecciona un registro de la tabla.", parent=self)
            return
        if not messagebox.askyesno("Eliminar", "¿Eliminar el registro seleccionado?\nNo se puede deshacer.", parent=self):
            return
        id_ = int(sel[0])
        self.db.eliminar(self.TABLA, id_)
        if self.editando == id_:
            self.limpiar()
        self.refrescar()

    # --- ganchos para las subclases ---
    def despues_de_construir(self):
        pass

    def opciones_filtro(self):
        return []

    def valores_tabla(self, fila):
        raise NotImplementedError

    def valores_desde_form(self):
        raise NotImplementedError

    def form_desde_fila(self, fila):
        raise NotImplementedError

    def poner_defaults(self):
        pass

    def antes_de_guardar(self, valores):
        """Texto de aviso que se muestra tras guardar un registro nuevo (por defecto, ninguno)."""
        return ""

    def al_refrescar(self):
        for clave, tabla in self.CATALOGOS_COMBO.items():
            self.w[clave]["values"] = self.db.nombres(tabla)
        for clave, (tabla, columna) in self.SUGERENCIAS.items():
            self.sugeridos[clave] = self.db.distintos(tabla, columna)
            self.w[clave]["values"] = self.sugeridos[clave][:300]

    def despues_de_guardar(self, valores):
        """Un valor nuevo escrito a mano en un desplegable pasa a formar parte de su catálogo."""
        for clave, tabla in self.CATALOGOS_COMBO.items():
            self.db.agregar_nombre(tabla, valores.get(clave))


# ── Pestaña 1: escuchas MW / SW / FM ─────────────────────────────────────

class PestanaEscuchas(PestanaCRUD):
    TABLA = "escuchas"
    ORDEN = "fecha_utc DESC, hora_utc DESC, id DESC"
    COLUMNAS_FORM = 6
    PERSISTENTES = ("zona", "fecha", "banda", "modo", "tipo", "radio", "antena")
    FOCO = "hora"
    LIMITE = 15
    CON_BUSQUEDA = False
    SUGERENCIAS = {"estacion": ("escuchas", "estacion"), "pais": ("escuchas", "pais"),
                   "sitio_tx": ("escuchas", "sitio_tx")}
    ZONAS = ("Local (sistema)", "UTC")
    CATALOGOS_COMBO = {"modo": "modos", "idioma": "idiomas", "tipo": "tipos_recepcion",
                       "radio": "radios", "antena": "antenas"}

    CAMPOS = (
        ("zona", "Hora ingresada en", "combo", ZONAS, 14),
        ("fecha", "Fecha (AAAA-MM-DD)", "entry", None, 16),
        ("hora", "Hora (HH:MM)", "entry", None, 8),
        ("banda", "Banda", "combo", ("MW", "SW", "FM"), 6),
        ("frecuencia", "Frecuencia (kHz)", "entry", None, 12),
        ("modo", "Modo", "combo", MODOS, 8),
        ("estacion", "Estación", "entry", None, 28),
        ("pais", "País", "entry", None, 14),
        ("idioma", "Idioma", "combo", (), 12),
        ("sitio_tx", "Sitio TX", "entry", None, 16),
        ("tipo", "Tipo", "combo", TIPOS, 12),
        ("sinpo", "SINPO", "entry", None, 8),
        ("radio", "Radio", "combo", (), 12),
        ("antena", "Antena", "combo", (), 14),
        ("rds_qsl", "QSL", "combo", ("", "Sí", "No"), 6),
        ("informe_enviado", "Informe enviado (fecha)", "entry", None, 12),
        ("qsl_fecha", "QSL recibida (fecha)", "entry", None, 12),
        ("sfi", "SFI", "entry", None, 6),
        ("k", "K", "entry", None, 6),
        ("a", "A", "entry", None, 6),
        ("notas", "Notas", "texto", None, 0),
    )

    COLUMNAS = (
        ("fecha_utc", "Fecha UTC", 90), ("hora_utc", "Hora UTC", 65), ("banda", "Banda", 50),
        ("frecuencia", "Frecuencia", 95), ("estacion", "Estación", 200), ("pais", "País", 100),
        ("idioma", "Idioma", 80), ("sinpo", "SINPO", 60), ("radio", "Radio", 80),
        ("antena", "Antena", 90), ("notas", "Notas", 260),
    )

    def opciones_filtro(self):
        # El filtro superior debe ofrecer las bandas realmente presentes en la BD.
        return self.db.distintos("escuchas", "banda")

    def despues_de_construir(self):
        for clave in ("fecha", "hora"):
            self.w[clave].bind("<KeyRelease>", self.actualizar_conversion)
        self.w["zona"].bind("<<ComboboxSelected>>", self.actualizar_conversion)
        self.w["banda"].bind("<<ComboboxSelected>>", self.al_cambiar_banda)
        self.w["frecuencia"].bind("<FocusOut>", self.autocompletar)
        self.w["rds_qsl"].bind("<<ComboboxSelected>>", self._al_qsl)
        ttk.Button(self.barra, text="Ahora", command=self.poner_ahora).pack(side="left", padx=(0, 6))
        ttk.Button(self.barra, text="Horarios…", command=self.ver_horarios).pack(side="left", padx=(0, 6))
        self.lbl_conv = ttk.Label(self.barra, text="", style="Conv.TLabel")
        self.lbl_conv.pack(side="left", padx=12)
        self.poner_defaults()
        self.poner_ahora()

    # --- comportamiento del formulario ---
    def _al_qsl(self, _evento=None):
        if self._leer("banda") != "FM" and self._leer("rds_qsl") == "Sí" and not self._leer("qsl_fecha"):
            self._escribir("qsl_fecha", hoy())

    def ver_horarios(self):
        """Abre la página de Horarios con esta frecuencia y esta hora UTC ya puestas."""
        banda = self._leer("banda")
        if banda == "FM":
            messagebox.showinfo("Horarios", "Los horarios de EiBi cubren onda media y onda corta, no FM.",
                                parent=self)
            return
        try:
            khz = a_khz(self._leer("frecuencia"), banda)
        except ValueError:
            khz = None
        try:
            fecha = validar_fecha(self._leer("fecha"))
            hora = normalizar_hora(self._leer("hora"))
            utc = (fecha, hora) if self._leer("zona") == "UTC" else a_utc(fecha, hora)
        except ValueError:
            utc = None          # sin hora válida se usa la hora UTC actual
        self.winfo_toplevel().abrir_horarios(khz, utc)

    def rellenar_desde_horario(self, khz, estacion):
        """Pasa a este formulario la frecuencia y la estación elegidas en la página de Horarios."""
        if self.editando is not None:
            self.limpiar()
        if 500 <= khz < 1800:
            self._escribir("banda", "MW")
        elif khz >= 1800:
            self._escribir("banda", "SW")
        self.al_cambiar_banda()
        self._escribir("frecuencia", f"{khz:g}")
        if estacion:
            self._escribir("estacion", estacion)
        self.autocompletar()
        self.w["hora"].focus_set()

    def antes_de_guardar(self, valores):
        return herramientas.aviso_guardado(self.db.con, valores)

    def _etiquetas_banda(self):
        banda = self._leer("banda")
        self.etiquetas["frecuencia"].config(text="Frecuencia (MHz)" if banda == "FM" else "Frecuencia (kHz)")
        self.etiquetas["rds_qsl"].config(text="RDS" if banda == "FM" else "QSL")

    def al_cambiar_banda(self, _evento=None):
        self._etiquetas_banda()
        banda = self._leer("banda")
        if self.editando is None and banda in DEFECTOS_BANDA:
            modo, tipo = DEFECTOS_BANDA[banda]
            self._escribir("modo", modo)
            self._escribir("tipo", tipo)

    def poner_defaults(self):
        if not self._leer("zona"):
            self._escribir("zona", self.ZONAS[0])
        if not self._leer("banda"):
            self._escribir("banda", "MW")
        modo, tipo = DEFECTOS_BANDA.get(self._leer("banda"), ("AM", "Broadcast"))
        if not self._leer("modo"):
            self._escribir("modo", modo)
        if not self._leer("tipo"):
            self._escribir("tipo", tipo)
        if not self._leer("fecha"):
            self.poner_ahora()
        self._etiquetas_banda()
        self.actualizar_conversion()

    def poner_ahora(self):
        ahora = datetime.now(timezone.utc) if self._leer("zona") == "UTC" else datetime.now()
        self._escribir("fecha", ahora.strftime("%Y-%m-%d"))
        self._escribir("hora", ahora.strftime("%H:%M"))
        self.actualizar_conversion()

    def actualizar_conversion(self, _evento=None):
        try:
            fecha = validar_fecha(self._leer("fecha"))
            hora = normalizar_hora(self._leer("hora"))
            if self._leer("zona") == "UTC":
                f_loc, h_loc = a_local(fecha, hora)
                f_utc, h_utc = fecha, hora
            else:
                f_loc, h_loc = fecha, hora
                f_utc, h_utc = a_utc(fecha, hora)
            texto = f"LOCAL: {f_loc} {h_loc}    |    UTC: {f_utc} {h_utc}"
        except ValueError:
            texto = ""
        self.lbl_conv.config(text=texto)

    def autocompletar(self, _evento=None):
        """Al salir del campo frecuencia, propone estación/país/idioma/sitio de la última vez."""
        if self.editando is not None:
            return
        try:
            banda = self._leer("banda")
            khz = a_khz(self._leer("frecuencia"), banda)
        except (ValueError, KeyError):
            return
        sugerencia = self.db.sugerir_estacion(banda, khz)
        if not sugerencia:
            return
        for clave in ("estacion", "pais", "idioma", "sitio_tx"):
            if not self._leer(clave) and sugerencia.get(clave):
                self._escribir(clave, sugerencia[clave])

    # --- validación y conversión formulario <-> base ---
    def valores_desde_form(self):
        fecha = validar_fecha(self._leer("fecha"))
        if not self._leer("hora"):
            # hora no anotada: se guarda solo la fecha
            f_utc, h_utc, f_loc, h_loc = fecha, "", fecha, ""
        else:
            hora = normalizar_hora(self._leer("hora"))
            if self._leer("zona") == "UTC":
                f_utc, h_utc = fecha, hora
                f_loc, h_loc = a_local(fecha, hora)
            else:
                f_loc, h_loc = fecha, hora
                f_utc, h_utc = a_utc(fecha, hora)

        banda = self._leer("banda")
        if banda not in RANGOS:
            raise ValueError("Elige la banda: MW, SW o FM.")
        khz = a_khz(self._leer("frecuencia"), banda)

        k = num_o_none(self._leer("k"), "K")
        if k is not None and not 0 <= k <= 9:
            raise ValueError("K debe estar entre 0 y 9.")

        rds_qsl = self._leer("rds_qsl")
        return {
            "fecha_utc": f_utc, "hora_utc": h_utc,
            "fecha_local": f_loc, "hora_local": h_loc,
            "banda": banda,
            "banda_m": banda_metros(khz) if banda == "SW" else None,
            "frecuencia_khz": khz,
            "estacion": self._leer("estacion"), "pais": self._leer("pais"),
            "idioma": self._leer("idioma"), "sitio_tx": self._leer("sitio_tx"),
            "tipo": self._leer("tipo"), "modo": self._leer("modo"),
            "sinpo": validar_sinpo(self._leer("sinpo")),
            "radio": self._leer("radio"), "antena": self._leer("antena"),
            "sfi": num_o_none(self._leer("sfi"), "SFI"), "k": k,
            "a": num_o_none(self._leer("a"), "A"),
            "rds": rds_qsl if banda == "FM" else None,
            "qsl": rds_qsl if banda != "FM" else None,
            "informe_enviado": validar_fecha(self._leer("informe_enviado")) if self._leer("informe_enviado") else "",
            "qsl_fecha": validar_fecha(self._leer("qsl_fecha")) if self._leer("qsl_fecha") else "",
            "notas": self._leer("notas"),
        }

    def form_desde_fila(self, fila):
        if fila["fecha_local"]:
            self._escribir("zona", self.ZONAS[0])
            self._escribir("fecha", fila["fecha_local"])
            self._escribir("hora", fila["hora_local"])
        else:
            self._escribir("zona", "UTC")
            self._escribir("fecha", fila["fecha_utc"])
            self._escribir("hora", fila["hora_utc"])
        banda = fila["banda"]
        self._escribir("banda", banda)
        self._escribir("frecuencia", frec_para_editar(fila["frecuencia_khz"], banda))
        for clave in ("estacion", "pais", "idioma", "sitio_tx", "tipo", "modo",
                      "sinpo", "radio", "antena", "notas"):
            self._escribir(clave, fila[clave])
        for clave in ("sfi", "k", "a"):
            self._escribir(clave, _g(fila[clave]))
        self._escribir("rds_qsl", fila["rds"] if banda == "FM" else fila["qsl"])
        self._escribir("informe_enviado", fila["informe_enviado"])
        self._escribir("qsl_fecha", fila["qsl_fecha"])
        self._etiquetas_banda()
        self.actualizar_conversion()

    def valores_tabla(self, fila):
        return (
            fila["fecha_utc"], fila["hora_utc"], fila["banda_m"] or fila["banda"],
            mostrar_frec(fila["frecuencia_khz"], fila["banda"]),
            _t(fila["estacion"]), _t(fila["pais"]), _t(fila["idioma"]), _t(fila["sinpo"]),
            _t(fila["radio"]), _t(fila["antena"]), _t(fila["notas"]).replace("\n", " "),
        )


# ── Pestaña 2: Frecuencias ──────────────────────────────────────────────

class PestanaVHF(PestanaCRUD):
    def __init__(self, padre, db):
        self.params_vars = {}      # nombre del parámetro -> StringVar de su cuadro
        self.params_extra = {}     # parámetros del registro cargado que el modo ya no define
        super().__init__(padre, db)

    TABLA = "frecuencias_vhf"
    ORDEN = "frecuencia_mhz ASC, id ASC"
    COLUMNAS_FORM = 5
    PERSISTENTES = ("modo", "servicio", "ciudad")
    FOCO = "frecuencia_mhz"
    FILTRO = ("servicio", "Servicio")
    CATALOGOS_COMBO = {"modo": "modos_vhf", "servicio": "servicios_vhf", "tipo": "tipos_vhf"}
    SUGERENCIAS = {"institucion": ("frecuencias_vhf", "institucion"),
                   "ciudad": ("frecuencias_vhf", "ciudad")}

    CAMPOS = (
        ("frecuencia_mhz", "Frecuencia (MHz)", "entry", None, 14),
        ("modo", "Modo", "combo", MODOS_VHF, 8),
        ("tono", "Tono CTCSS / DCS", "entry", None, 14),
        ("servicio", "Servicio", "combo", SERVICIOS_VHF, 20),
        ("tipo", "Tipo", "combo", TIPOS_VHF, 12),
        ("institucion", "Institución", "entry", None, 34),
        ("ciudad", "Ciudad / zona", "entry", None, 22),
        ("verificada", "Verificada", "combo", ("", "Sí", "No"), 6),
        ("fecha_verif", "Fecha verif.", "entry", None, 12),
        ("notas", "Notas", "texto", None, 0),
    )

    COLUMNAS = (
        ("frecuencia", "MHz", 90), ("modo", "Modo", 60), ("tono", "Tono", 80),
        ("servicio", "Servicio", 130), ("institucion", "Institución", 230),
        ("ciudad", "Ciudad / zona", 140), ("tipo", "Tipo", 90),
        ("verificada", "Verif.", 55), ("fecha_verif", "Fecha verif.", 90),
        ("parametros", "Parámetros", 150), ("notas", "Notas", 260),
    )

    def despues_de_construir(self):
        self.w["verificada"].bind("<<ComboboxSelected>>", self._al_verificar)
        # Fila de parámetros del modo: sus cuadros los define el catálogo «Modos VHF»
        self.marco_params = ttk.LabelFrame(self, text="Parámetros del modo", padding=(8, 4))
        self.marco_params.pack(fill="x", pady=(6, 0), after=self.marco_form)
        self.cuadros_params = ttk.Frame(self.marco_params)
        self.cuadros_params.pack(side="left", fill="x", expand=True)
        ttk.Button(self.marco_params, text="Definir…",
                   command=lambda: self.winfo_toplevel().administrar_catalogos("modos_vhf")
                   ).pack(side="right")
        for evento in ("<<ComboboxSelected>>", "<FocusOut>", "<Return>"):
            self.w["modo"].bind(evento, self._actualizar_params)
        self._actualizar_params()
        ttk.Button(self.barra, text="Exportar a CHIRP…", command=self.exportar_chirp).pack(side="left", padx=(0, 6))
        self.poner_defaults()

    def exportar_chirp(self):
        """Exporta lo que se ve en la tabla (respeta filtro, búsqueda y orden) en CSV de CHIRP."""
        ids = [int(i) for i in self.tree.get_children()]
        if not ids:
            messagebox.showinfo("Exportar", "No hay frecuencias en la tabla.", parent=self)
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar a CHIRP", defaultextension=".csv",
            initialfile="radiolog_chirp.csv", filetypes=[("CSV", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        filas = [f for f in (self.db.obtener(self.TABLA, i) for i in ids) if f is not None]
        try:
            exportadas, omitidas = herramientas.exportar_chirp(ruta, filas)
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self)
            return
        texto = f"{exportadas} frecuencias exportadas a {Path(ruta).name}"
        if omitidas:
            texto += f" ({omitidas} omitidas por ser modos digitales)"
        self.mostrar_aviso(texto + ".")

    def _actualizar_params(self, _evento=None, guardados=None):
        """Dibuja los cuadros del modo elegido. Lo ya escrito se conserva si el nombre coincide."""
        if not hasattr(self, "cuadros_params"):
            return
        etiquetas = self.db.parametros_modo(self._leer("modo"))
        if guardados is not None:
            self.params_extra = {k: v for k, v in guardados.items() if k not in etiquetas}
        etiquetas = etiquetas + [k for k in self.params_extra if k not in etiquetas]
        escrito = dict(guardados) if guardados is not None else {k: v.get() for k, v in self.params_vars.items()}
        if list(self.params_vars) == etiquetas and (etiquetas or self.cuadros_params.winfo_children()):
            # mismos cuadros: no se redibujan (así no se pierde el foco al hacer clic en uno)
            if guardados is not None:
                for k, var in self.params_vars.items():
                    var.set(escrito.get(k, ""))
            return
        for hijo in self.cuadros_params.winfo_children():
            hijo.destroy()
        self.params_vars = {}
        for etiqueta in etiquetas:
            celda = ttk.Frame(self.cuadros_params)
            celda.pack(side="left", padx=(0, 12))
            ttk.Label(celda, text=etiqueta).pack(anchor="w")
            var = tk.StringVar(value=escrito.get(etiqueta, ""))
            ttk.Entry(celda, textvariable=var, width=12).pack(anchor="w")
            self.params_vars[etiqueta] = var
        if not etiquetas:
            ttk.Label(self.cuadros_params, style="Conv.TLabel",
                      text="Este modo no tiene parámetros extra.").pack(anchor="w")

    def limpiar(self):
        super().limpiar()
        self.params_extra = {}
        for var in self.params_vars.values():
            var.set("")
        self._actualizar_params()

    def al_refrescar(self):
        super().al_refrescar()
        self._actualizar_params()

    def _al_verificar(self, _evento=None):
        if self._leer("verificada") == "Sí" and not self._leer("fecha_verif"):
            self._escribir("fecha_verif", datetime.now().strftime("%Y-%m-%d"))

    def poner_defaults(self):
        if not self._leer("modo"):
            self._escribir("modo", "FM")

    def opciones_filtro(self):
        return self.db.distintos("frecuencias_vhf", "servicio")

    def valores_desde_form(self):
        try:
            mhz = float(self._leer("frecuencia_mhz").replace(",", "."))
        except ValueError:
            raise ValueError("La frecuencia debe ser un número en MHz (ej. 154.280).") from None
        if not 1 <= mhz <= 1300:
            raise ValueError("Frecuencia fuera de rango (1 a 1300 MHz).")
        servicio = self._leer("servicio")
        if not servicio:
            raise ValueError("Indica el servicio (Bomberos, Ambulancia, etc.).")
        fecha_verif = self._leer("fecha_verif")
        if fecha_verif:
            fecha_verif = validar_fecha(fecha_verif)
        return {
            "frecuencia_mhz": mhz,
            "modo": self._leer("modo"), "tono": self._leer("tono"),
            "servicio": servicio, "institucion": self._leer("institucion"),
            "ciudad": self._leer("ciudad"), "tipo": self._leer("tipo"),
            "verificada": self._leer("verificada"), "fecha_verif": fecha_verif,
            "parametros": json.dumps(
                {k: v.get().strip() for k, v in self.params_vars.items() if v.get().strip()},
                ensure_ascii=False) if any(v.get().strip() for v in self.params_vars.values()) else "",
            "notas": self._leer("notas"),
        }

    def form_desde_fila(self, fila):
        self._escribir("frecuencia_mhz", fmt_mhz(fila["frecuencia_mhz"]))
        for clave in ("modo", "tono", "servicio", "institucion", "ciudad", "tipo",
                      "verificada", "fecha_verif", "notas"):
            self._escribir(clave, fila[clave])
        self._actualizar_params(guardados=leer_parametros(fila["parametros"]))

    def valores_tabla(self, fila):
        return (
            fmt_mhz(fila["frecuencia_mhz"]), _t(fila["modo"]), _t(fila["tono"]),
            _t(fila["servicio"]), _t(fila["institucion"]), _t(fila["ciudad"]),
            _t(fila["tipo"]), _t(fila["verificada"]), _t(fila["fecha_verif"]),
            fmt_parametros(fila["parametros"]), _t(fila["notas"]).replace("\n", " "),
        )


# ── Pestaña: historial de escuchas (filtrar, ordenar, exportar) ──────────

class PestanaHistorial(ttk.Frame):
    """Todas las escuchas guardadas, con filtros, orden por columna y acciones."""

    COLUMNAS = (
        ("fecha_utc", "Fecha UTC", 90), ("hora_utc", "Hora UTC", 65), ("banda", "Banda", 55),
        ("frecuencia", "Frecuencia", 95), ("estacion", "Estación", 190), ("pais", "País", 100),
        ("idioma", "Idioma", 80), ("modo", "Modo", 50), ("sinpo", "SINPO", 60),
        ("radio", "Radio", 75), ("antena", "Antena", 85), ("qsl", "QSL", 105),
        ("nuevo", "Novedad", 115), ("notas", "Notas", 220),
    )
    ESTADOS_QSL = (TODOS, "Sin informe enviado", "Informe enviado, sin QSL", "QSL recibida")
    NOVEDADES = (TODOS, "País nuevo", "Estación nueva")

    def __init__(self, padre, db):
        super().__init__(padre, padding=8)
        self.db = db
        self.orden_col, self.orden_desc = None, False
        self.registros = []          # [(fila, valores)] lo que se ve ahora en la tabla
        self.indices = {c[0]: i for i, c in enumerate(self.COLUMNAS)}
        self.combos = {}
        self._pendiente = None
        self.v = {k: tk.StringVar(value=TODOS if k in ("banda", "pais", "idioma", "estado", "novedad") else "")
                  for k in ("busqueda", "banda", "pais", "idioma", "estado", "novedad",
                            "desde", "hasta", "frec")}
        self._construir_filtros()
        self._construir_botones()
        self._construir_tabla()
        self.refrescar()

    # --- construcción ---
    def _construir_filtros(self):
        marco = ttk.LabelFrame(self, text="Filtros", padding=8)
        marco.pack(fill="x")

        def entrada(fila, texto, clave, ancho):
            ttk.Label(fila, text=texto).pack(side="left", padx=(0, 4))
            ttk.Entry(fila, textvariable=self.v[clave], width=ancho).pack(side="left", padx=(0, 14))
            self.v[clave].trace_add("write", lambda *_: self._programar_refresco())

        def combo(fila, texto, clave, ancho, valores=()):
            ttk.Label(fila, text=texto).pack(side="left", padx=(0, 4))
            cb = ttk.Combobox(fila, textvariable=self.v[clave], state="readonly", width=ancho,
                              values=list(valores))
            cb.pack(side="left", padx=(0, 14))
            cb.bind("<<ComboboxSelected>>", lambda _e: self.refrescar())
            self.combos[clave] = cb

        fila1 = ttk.Frame(marco)
        fila1.pack(fill="x")
        entrada(fila1, "Buscar:", "busqueda", 26)
        combo(fila1, "Banda:", "banda", 7)
        combo(fila1, "País:", "pais", 16)
        combo(fila1, "Idioma:", "idioma", 12)
        fila2 = ttk.Frame(marco)
        fila2.pack(fill="x", pady=(6, 0))
        entrada(fila2, "Desde:", "desde", 11)
        entrada(fila2, "Hasta:", "hasta", 11)
        entrada(fila2, "Frecuencia:", "frec", 9)
        combo(fila2, "QSL:", "estado", 22, self.ESTADOS_QSL)
        combo(fila2, "Novedad:", "novedad", 13, self.NOVEDADES)
        ttk.Button(fila2, text="Limpiar filtros", command=self.limpiar_filtros).pack(side="left")

    def _construir_botones(self):
        fila = ttk.Frame(self)
        fila.pack(fill="x", pady=8)
        for texto, comando in (("Editar", self.editar), ("Eliminar", self.eliminar),
                               ("Informe de recepción…", self.informe),
                               ("Marcar informe enviado", self.marcar_informe),
                               ("Marcar QSL recibida", self.marcar_qsl),
                               ("Misma frecuencia", self.misma_frecuencia),
                               ("Exportar CSV…", self.exportar_csv)):
            ttk.Button(fila, text=texto, command=comando).pack(side="left", padx=(0, 6))
        self.lbl_contador = ttk.Label(fila, text="")
        self.lbl_contador.pack(side="right")
        self.lbl_aviso = ttk.Label(self, text="", style="Aviso.TLabel")
        self.lbl_aviso.pack(fill="x")

    def _construir_tabla(self):
        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True, pady=(4, 0))
        claves = [c[0] for c in self.COLUMNAS]
        self.tree = ttk.Treeview(marco, columns=claves, show="headings", selectmode="extended")
        for clave, encabezado, ancho in self.COLUMNAS:
            self.tree.heading(clave, text=encabezado, command=lambda c=clave: self.ordenar_por(c))
            self.tree.column(clave, width=ancho, anchor="w")
        sb = ttk.Scrollbar(marco, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=sx.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        sx.pack(fill="x")
        self.tree.bind("<Double-1>", lambda _e: self.editar())
        self.tree.bind("<Delete>", lambda _e: self.eliminar())

    def aplicar_colores(self, p):
        for cb in self.combos.values():
            colorear_popdown(cb, p)

    # --- consulta y orden ---
    def _programar_refresco(self):
        """Espera un instante tras la última tecla antes de volver a consultar."""
        if self._pendiente is not None:
            self.after_cancel(self._pendiente)
        self._pendiente = self.after(250, self._refrescar_diferido)

    def _refrescar_diferido(self):
        self._pendiente = None
        self.refrescar()

    def _fecha(self, clave):
        """None si está vacía, False si no es una fecha válida, 'AAAA-MM-DD' si lo es."""
        t = self.v[clave].get().strip()
        if not t:
            return None
        try:
            return validar_fecha(t)
        except ValueError:
            return False

    def _consultar(self):
        cond, params, avisos = [], [], []
        for clave in ("banda", "pais", "idioma"):
            valor = self.v[clave].get()
            if valor and valor != TODOS:
                cond.append(f"{clave} = ?")
                params.append(valor)
        for clave, op in (("desde", ">="), ("hasta", "<=")):
            f = self._fecha(clave)
            if f:
                cond.append(f"fecha_utc {op} ?")
                params.append(f)
            elif f is False and len(self.v[clave].get().strip()) >= 10:
                avisos.append("fecha inválida (usa AAAA-MM-DD)")
        txt = self.v["frec"].get().strip()
        if txt:
            try:
                khz, tol = frec_libre(txt)
                cond.append("ABS(frecuencia_khz - ?) <= ?")
                params += [khz, tol]
            except ValueError:
                avisos.append("la frecuencia debe ser un número")
        recibida = "(COALESCE(qsl, '') = 'Sí' OR COALESCE(qsl_fecha, '') <> '')"
        enviado = "COALESCE(informe_enviado, '') <> ''"
        estado = self.v["estado"].get()
        if estado == self.ESTADOS_QSL[1]:
            cond.append(f"NOT {recibida} AND NOT {enviado}")
        elif estado == self.ESTADOS_QSL[2]:
            cond.append(f"{enviado} AND NOT {recibida}")
        elif estado == self.ESTADOS_QSL[3]:
            cond.append(recibida)
        sql = "SELECT * FROM escuchas"
        if cond:
            sql += " WHERE " + " AND ".join(cond)
        sql += " ORDER BY fecha_utc DESC, hora_utc DESC, id DESC"
        return self.db.con.execute(sql, params).fetchall(), avisos

    def valores(self, fila, marca):
        return (
            fila["fecha_utc"], _t(fila["hora_utc"]), fila["banda_m"] or fila["banda"],
            mostrar_frec(fila["frecuencia_khz"], fila["banda"]), _t(fila["estacion"]),
            _t(fila["pais"]), _t(fila["idioma"]), _t(fila["modo"]), _t(fila["sinpo"]),
            _t(fila["radio"]), _t(fila["antena"]), estado_qsl(fila), marca,
            _t(fila["notas"]).replace("\n", " "),
        )

    def refrescar(self):
        for clave in ("banda", "pais", "idioma"):
            self.combos[clave]["values"] = [TODOS] + self.db.distintos("escuchas", clave)
        filas, avisos = self._consultar()
        nuevos = herramientas.novedades(self.db.con)
        texto = normalizar(self.v["busqueda"].get())
        solo = self.v["novedad"].get()
        registros = []
        for fila in filas:
            marca = nuevos.get(fila["id"], "")
            if solo == self.NOVEDADES[1] and "País" not in marca:
                continue
            if solo == self.NOVEDADES[2] and "Estación" not in marca and "estación" not in marca:
                continue
            valores = self.valores(fila, marca)
            if texto and texto not in normalizar(" ".join(valores)):
                continue
            registros.append((fila, valores))
        if self.orden_col is not None:
            if self.orden_col == "frecuencia":
                registros.sort(key=lambda r: r[0]["frecuencia_khz"], reverse=self.orden_desc)
            else:
                i = self.indices[self.orden_col]
                registros.sort(key=lambda r: clave_natural(r[1][i]), reverse=self.orden_desc)
        self.registros = registros
        self.tree.delete(*self.tree.get_children())
        for fila, valores in registros:
            self.tree.insert("", "end", iid=str(fila["id"]), values=valores)
        for clave, encabezado, _ancho in self.COLUMNAS:
            flecha = (" ▼" if self.orden_desc else " ▲") if clave == self.orden_col else ""
            self.tree.heading(clave, text=encabezado + flecha)
        total = self.db.contar("escuchas")
        extra = ("   ·   Revisa el filtro: " + "; ".join(avisos)) if avisos else ""
        self.lbl_contador.config(text=f"{len(registros)} de {total} escuchas{extra}")

    def ordenar_por(self, clave):
        """Clic en un encabezado: ordena por esa columna; otro clic invierte el orden."""
        self.orden_desc = (not self.orden_desc) if self.orden_col == clave else False
        self.orden_col = clave
        self.refrescar()

    def limpiar_filtros(self):
        for clave, var in self.v.items():
            var.set(TODOS if clave in ("banda", "pais", "idioma", "estado", "novedad") else "")
        self.refrescar()

    # --- acciones sobre lo seleccionado ---
    def _ids(self, avisar=True):
        ids = [int(i) for i in self.tree.selection()]
        if not ids and avisar:
            messagebox.showinfo("Escuchas", "Selecciona una o más escuchas de la tabla.", parent=self)
        return ids

    def editar(self):
        ids = self._ids()
        if ids:
            self.winfo_toplevel().editar_escucha(ids[0])

    def eliminar(self):
        ids = self._ids()
        if not ids:
            return
        if not messagebox.askyesno("Eliminar", f"¿Eliminar {len(ids)} escucha(s)?\nNo se puede deshacer.",
                                   parent=self):
            return
        for i in ids:
            self.db.eliminar("escuchas", i)
        self.winfo_toplevel().escuchas_eliminadas(ids)
        self.refrescar()
        self.lbl_aviso.config(text=f"{len(ids)} escucha(s) eliminada(s).")

    def informe(self):
        ids = self._ids()
        if ids:
            DialogoInforme(self.winfo_toplevel(), self.db, self.db.obtener("escuchas", ids[0]),
                           self.refrescar)

    def _marcar(self, columnas, mensaje):
        ids = self._ids()
        if not ids:
            return
        for i in ids:
            self.db.actualizar("escuchas", i, columnas)
        self.refrescar()
        self.lbl_aviso.config(text=f"{len(ids)} escucha(s) {mensaje}.")

    def marcar_informe(self):
        self._marcar({"informe_enviado": hoy()}, "marcada(s) con informe enviado hoy")

    def marcar_qsl(self):
        self._marcar({"qsl": "Sí", "qsl_fecha": hoy()}, "marcada(s) con QSL recibida hoy")

    def misma_frecuencia(self):
        """Filtra la tabla para ver todo lo que has escuchado en la frecuencia seleccionada."""
        ids = self._ids()
        if not ids:
            return
        fila = self.db.obtener("escuchas", ids[0])
        self.limpiar_filtros()
        self.v["frec"].set(frec_para_editar(fila["frecuencia_khz"], fila["banda"]))
        self.refrescar()

    def exportar_csv(self):
        if not self.registros:
            messagebox.showinfo("Exportar", "No hay escuchas en la tabla.", parent=self)
            return
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar escuchas a CSV", defaultextension=".csv",
            initialfile=f"escuchas_{hoy()}.csv", filetypes=[("CSV", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            n = herramientas.exportar_escuchas_csv(ruta, [r[0] for r in self.registros])
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self)
            return
        self.lbl_aviso.config(text=f"{n} escuchas exportadas a {Path(ruta).name} (separador «;», UTF-8).")


# ── Informe de recepción ─────────────────────────────────────────────────

def mis_datos(db):
    return {c: db.get_config(f"yo_{c}", "") for c in ("nombre", "indicativo", "qth", "correo")}


class DialogoMisDatos(tk.Toplevel):
    """Nombre, indicativo, ubicación y correo que se usan en los informes de recepción."""
    CAMPOS = (("nombre", "Nombre"), ("indicativo", "Indicativo / identificación (opcional)"),
              ("qth", "Ubicación (ciudad, país)"), ("correo", "Correo electrónico"))

    def __init__(self, padre, db, al_guardar=None):
        super().__init__(padre)
        self.db, self.al_guardar = db, al_guardar
        self.title("Mis datos para los informes")
        self.configure(background=padre.paleta["fondo"])
        self.transient(padre)
        marco = ttk.Frame(self, padding=14)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text="Se usan en la firma y en la ubicación de recepción de cada informe.",
                  style="Conv.TLabel").pack(anchor="w", pady=(0, 10))
        self.vars = {}
        for clave, etiqueta in self.CAMPOS:
            ttk.Label(marco, text=etiqueta).pack(anchor="w")
            var = tk.StringVar(value=db.get_config(f"yo_{clave}", ""))
            ttk.Entry(marco, textvariable=var, width=46).pack(anchor="w", pady=(0, 8))
            self.vars[clave] = var
        botones = ttk.Frame(marco)
        botones.pack(fill="x", pady=(6, 0))
        ttk.Button(botones, text="Guardar", command=self._guardar).pack(side="right")
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _guardar(self):
        for clave, var in self.vars.items():
            self.db.set_config(f"yo_{clave}", var.get().strip())
        if self.al_guardar:
            self.al_guardar()
        self.destroy()


class DialogoInforme(tk.Toplevel):
    """Informe de recepción listo para copiar, editar, guardar y enviar a la emisora."""

    def __init__(self, padre, db, fila, al_cambiar):
        super().__init__(padre)
        p = padre.paleta
        self.padre, self.db, self.fila, self.al_cambiar = padre, db, fila, al_cambiar
        self.title(f"Informe de recepción — {fila['estacion'] or 'sin estación'}")
        self.geometry("780x660")
        self.configure(background=p["fondo"])
        self.transient(padre)

        arriba = ttk.Frame(self, padding=(10, 8))
        arriba.pack(fill="x")
        ttk.Label(arriba, text="Idioma del informe:").pack(side="left")
        self.idioma = tk.StringVar(value="es")
        for valor, texto in (("es", "Español"), ("en", "English")):
            ttk.Radiobutton(arriba, text=texto, value=valor, variable=self.idioma,
                            command=self.generar).pack(side="left", padx=8)
        ttk.Button(arriba, text="Mis datos…",
                   command=lambda: DialogoMisDatos(padre, db, self.generar)).pack(side="right")

        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True, padx=10)
        self.txt = tk.Text(marco, wrap="word", font="TkFixedFont", background=p["campo"],
                           foreground=p["texto"], insertbackground=p["texto"], relief="flat",
                           highlightthickness=1, highlightbackground=p["borde"])
        sb = ttk.Scrollbar(marco, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        botones = ttk.Frame(self, padding=10)
        botones.pack(fill="x")
        ttk.Button(botones, text="Copiar", command=self.copiar).pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Guardar como .txt…", command=self.guardar).pack(side="left", padx=(0, 6))
        ttk.Button(botones, text="Marcar como enviado", command=self.marcar_enviado).pack(side="left")
        ttk.Button(botones, text="Cerrar", command=self.destroy).pack(side="right")
        self.lbl = ttk.Label(botones, text="", style="Aviso.TLabel")
        self.lbl.pack(side="right", padx=12)
        self.generar()

    def generar(self):
        texto = herramientas.informe_recepcion(self.fila, mis_datos(self.db), self.idioma.get())
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", texto)

    def _contenido(self):
        return self.txt.get("1.0", "end").strip() + "\n"

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self._contenido())
        self.lbl.config(text="Copiado al portapapeles.")

    def guardar(self):
        base = re.sub(r"[^\w.-]+", "_", f"informe_{self.fila['estacion'] or 'escucha'}_{self.fila['fecha_utc']}")
        ruta = filedialog.asksaveasfilename(parent=self, title="Guardar informe", defaultextension=".txt",
                                            initialfile=base + ".txt", filetypes=[("Texto", "*.txt")])
        if not ruta:
            return
        try:
            Path(ruta).write_text(self._contenido(), encoding="utf-8")
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self)
            return
        self.lbl.config(text=f"Guardado: {Path(ruta).name}")

    def marcar_enviado(self):
        self.db.actualizar("escuchas", self.fila["id"], {"informe_enviado": hoy()})
        self.al_cambiar()
        self.lbl.config(text="Marcado como enviado hoy.")


# ── Horarios de emisoras (EiBi) ──────────────────────────────────────────

class PaginaHorarios(ttk.Frame):
    """Qué emisoras de onda corta/media están al aire, según el CSV de EiBi."""

    COLUMNAS = (("khz", "kHz", 75), ("hora", "Hora UTC", 95), ("dias", "Días", 75), ("itu", "ITU", 50),
                ("estacion", "Estación", 240), ("idioma", "Idioma", 60), ("objetivo", "Objetivo", 70),
                ("notas", "Notas", 170))
    LIMITE = 1000

    def __init__(self, padre, db):
        super().__init__(padre, padding=8)
        self.db = db
        self.orden_col, self.orden_desc = None, False
        self.filas = {}                    # id -> fila de la tabla horarios que se ve ahora
        self.fecha_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._pendiente = None
        self.v = {"frec": tk.StringVar(), "tol": tk.StringVar(value="1"),
                  "hora": tk.StringVar(), "texto": tk.StringVar()}
        self.var_hora = tk.BooleanVar(value=False)
        self._construir()
        self.refrescar()

    def _construir(self):
        arriba = ttk.Frame(self)
        arriba.pack(fill="x")
        self.lbl_origen = ttk.Label(arriba, text="", style="Conv.TLabel")
        self.lbl_origen.pack(side="left")
        ttk.Button(arriba, text="Importar CSV de EiBi…", command=self.importar).pack(side="right")

        marco = ttk.LabelFrame(self, text="Buscar", padding=8)
        marco.pack(fill="x", pady=(8, 0))
        fila = ttk.Frame(marco)
        fila.pack(fill="x")
        ttk.Label(fila, text="Frecuencia (kHz):").pack(side="left", padx=(0, 4))
        ttk.Entry(fila, textvariable=self.v["frec"], width=10).pack(side="left")
        ttk.Label(fila, text="±").pack(side="left", padx=4)
        ttk.Entry(fila, textvariable=self.v["tol"], width=4).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(fila, text="Solo al aire a las", variable=self.var_hora,
                        command=self.refrescar).pack(side="left")
        ttk.Entry(fila, textvariable=self.v["hora"], width=7).pack(side="left", padx=4)
        ttk.Label(fila, text="UTC").pack(side="left")
        ttk.Button(fila, text="Ahora", command=self.ahora).pack(side="left", padx=(8, 14))
        ttk.Label(fila, text="Estación / idioma / país:").pack(side="left", padx=(0, 4))
        ttk.Entry(fila, textvariable=self.v["texto"], width=22).pack(side="left", padx=(0, 14))
        ttk.Button(fila, text="Limpiar", command=self.limpiar).pack(side="left")
        for var in self.v.values():
            var.trace_add("write", lambda *_: self._programar_refresco())

        acciones = ttk.Frame(self)
        acciones.pack(fill="x", pady=8)
        ttk.Button(acciones, text="Usar en Ingreso", command=self.usar).pack(side="left")
        self.lbl_contador = ttk.Label(acciones, text="")
        self.lbl_contador.pack(side="right")

        marco_t = ttk.Frame(self)
        marco_t.pack(fill="both", expand=True)
        claves = [c[0] for c in self.COLUMNAS]
        self.tree = ttk.Treeview(marco_t, columns=claves, show="headings", selectmode="browse")
        for clave, encabezado, ancho in self.COLUMNAS:
            self.tree.heading(clave, text=encabezado, command=lambda c=clave: self.ordenar_por(c))
            self.tree.column(clave, width=ancho, anchor="w")
        sb = ttk.Scrollbar(marco_t, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self.usar())

    def _programar_refresco(self):
        if self._pendiente is not None:
            self.after_cancel(self._pendiente)
        self._pendiente = self.after(250, self._refrescar_diferido)

    def _refrescar_diferido(self):
        self._pendiente = None
        self.refrescar()

    def ahora(self):
        ahora = datetime.now(timezone.utc)
        self.fecha_utc = ahora.strftime("%Y-%m-%d")
        self.v["hora"].set(ahora.strftime("%H:%M"))
        self.var_hora.set(True)
        self.refrescar()

    def fijar(self, khz=None, utc=None):
        """Deja puesta la búsqueda: frecuencia y (fecha, hora) UTC; sin hora usa la actual."""
        self.v["frec"].set(f"{khz:g}" if khz else "")
        if utc is None:
            ahora = datetime.now(timezone.utc)
            utc = (ahora.strftime("%Y-%m-%d"), ahora.strftime("%H:%M"))
        self.fecha_utc = utc[0]
        self.v["hora"].set(utc[1])
        self.var_hora.set(True)

    def limpiar(self):
        for var in self.v.values():
            var.set("")
        self.v["tol"].set("1")
        self.var_hora.set(False)
        self.refrescar()

    def importar(self):
        ruta = filedialog.askopenfilename(
            parent=self, title="Importar horarios de EiBi",
            filetypes=[("CSV de EiBi", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            n, descartadas = herramientas.importar_eibi(self.db.con, ruta)
        except (ValueError, OSError) as e:
            messagebox.showerror("No se pudo importar", str(e), parent=self)
            return
        self.refrescar()
        messagebox.showinfo("Horarios importados",
                            f"{n:,} líneas importadas ({descartadas} descartadas).", parent=self)

    def refrescar(self):
        n, origen = herramientas.resumen_horarios(self.db.con)
        self.lbl_origen.config(text=(
            f"{n:,} líneas  ·  {origen}" if n else
            "Sin horarios. Baja el CSV de EiBi (www.eibispace.de, p. ej. sked-b26.csv) e impórtalo."))
        avisos, khz, tol, minuto, dia = [], None, 1.0, None, None
        txt = self.v["frec"].get().strip()
        if txt:
            try:
                khz = float(txt.replace(",", "."))
            except ValueError:
                avisos.append("la frecuencia debe ser un número en kHz")
        try:
            tol = abs(float(self.v["tol"].get().replace(",", "."))) if self.v["tol"].get().strip() else 1.0
        except ValueError:
            avisos.append("la tolerancia debe ser un número")
        if self.var_hora.get():
            try:
                h = normalizar_hora(self.v["hora"].get())
                minuto = int(h[:2]) * 60 + int(h[3:])
                dia = datetime.strptime(self.fecha_utc, "%Y-%m-%d").weekday()
            except ValueError:
                avisos.append("hora inválida (HH:MM)")
        filas = herramientas.buscar_horarios(self.db.con, khz, tol, minuto, dia,
                                             self.v["texto"].get(), self.LIMITE)
        registros = []
        for r in filas:
            valores = (f"{r['khz']:g}", f"{herramientas.fmt_hhmm(r['inicio'])}-{herramientas.fmt_hhmm(r['fin'])}",
                       _t(r["dias"]), _t(r["itu"]), _t(r["estacion"]), _t(r["idioma"]),
                       _t(r["objetivo"]), _t(r["notas"]))
            registros.append((r, valores))
        if self.orden_col is not None:
            i = [c[0] for c in self.COLUMNAS].index(self.orden_col)
            registros.sort(key=lambda x: clave_natural(x[1][i]), reverse=self.orden_desc)
        self.filas = {r["id"]: r for r, _v in registros}
        self.tree.delete(*self.tree.get_children())
        for r, valores in registros:
            self.tree.insert("", "end", iid=str(r["id"]), values=valores)
        for clave, encabezado, _ancho in self.COLUMNAS:
            flecha = (" ▼" if self.orden_desc else " ▲") if clave == self.orden_col else ""
            self.tree.heading(clave, text=encabezado + flecha)
        texto = f"{len(registros)} resultados"
        if len(registros) >= self.LIMITE:
            texto += f" (solo los primeros {self.LIMITE}: afina la búsqueda)"
        if avisos:
            texto += "   ·   Revisa: " + "; ".join(avisos)
        self.lbl_contador.config(text=texto)

    def ordenar_por(self, clave):
        self.orden_desc = (not self.orden_desc) if self.orden_col == clave else False
        self.orden_col = clave
        self.refrescar()

    def usar(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Horarios", "Selecciona una línea de la tabla.", parent=self)
            return
        r = self.filas.get(int(sel[0]))
        if r is not None:
            self.winfo_toplevel().usar_en_ingreso(r["khz"], r["estacion"] or "")


# ── Estadísticas ─────────────────────────────────────────────────────────

class PaginaEstadisticas(ttk.Frame):
    """Resumen en texto de tu registro: bandas, meses, horas, países y estaciones."""

    def __init__(self, padre, db):
        super().__init__(padre, padding=8)
        self.db = db
        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(0, 6))
        ttk.Button(barra, text="Actualizar", command=self.refrescar).pack(side="left")
        ttk.Button(barra, text="Copiar", command=self.copiar).pack(side="left", padx=8)
        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True)
        self.txt = tk.Text(marco, wrap="none", font="TkFixedFont", relief="flat", highlightthickness=1)
        sb = ttk.Scrollbar(marco, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.refrescar()

    def aplicar_colores(self, p):
        self.txt.configure(background=p["campo"], foreground=p["texto"], insertbackground=p["texto"],
                           highlightbackground=p["borde"])

    def refrescar(self):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", herramientas.reporte_estadisticas(self.db.con))
        self.txt.configure(state="disabled")

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.txt.get("1.0", "end").strip())


# ── Guía de uso y «Acerca de» ────────────────────────────────────────────

class PaginaGuia(ttk.Frame):
    """El manual dentro del programa: temas a la izquierda, texto a la derecha."""

    def __init__(self, padre, db):
        super().__init__(padre, padding=8)
        self.db = db
        self.visibles = []                 # posiciones de ayuda.SECCIONES que se ven en la lista
        self.v_buscar = tk.StringVar()
        izq = ttk.Frame(self)
        izq.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(izq, text="Buscar en la guía:").pack(anchor="w")
        ttk.Entry(izq, textvariable=self.v_buscar, width=30).pack(fill="x", pady=(2, 8))
        self.lista = tk.Listbox(izq, width=30, exportselection=False, activestyle="none",
                                relief="flat", highlightthickness=1, font=fuente(10))
        self.lista.pack(fill="y", expand=True)
        ttk.Button(izq, text=f"Acerca de {APP_NOMBRE}…",
                   command=lambda: self.winfo_toplevel().acerca_de()).pack(fill="x", pady=(8, 0))
        der = ttk.Frame(self)
        der.pack(side="left", fill="both", expand=True)
        self.txt = tk.Text(der, wrap="word", relief="flat", highlightthickness=1, padx=16, pady=12,
                           font=fuente(10), cursor="arrow")
        sb = ttk.Scrollbar(der, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.txt.tag_configure("titulo", font=fuente(16, "bold"), spacing3=8)
        self.txt.tag_configure("sub", font=fuente(11, "bold"), spacing1=10, spacing3=3)
        self.txt.tag_configure("item", lmargin1=14, lmargin2=28)
        self.txt.tag_configure("hallazgo")
        self.lista.bind("<<ListboxSelect>>", lambda _e: self.mostrar())
        self.v_buscar.trace_add("write", lambda *_: self.filtrar())
        self.filtrar()

    def aplicar_colores(self, p):
        self.lista.configure(background=p["campo"], foreground=p["texto"], selectbackground=p["acento"],
                             selectforeground="#ffffff", highlightbackground=p["borde"])
        self.txt.configure(background=p["campo"], foreground=p["texto"], insertbackground=p["texto"],
                           highlightbackground=p["borde"], selectbackground=p["acento"])
        self.txt.tag_configure("titulo", foreground=p["texto"])
        self.txt.tag_configure("sub", foreground=p["conv"])
        self.txt.tag_configure("hallazgo", background=p["acento"], foreground="#ffffff")

    def _actual(self):
        """Posición en ayuda.SECCIONES del tema seleccionado (o None)."""
        sel = self.lista.curselection()
        return self.visibles[sel[0]] if sel and sel[0] < len(self.visibles) else None

    def filtrar(self):
        consulta = normalizar(self.v_buscar.get())
        anterior = self._actual()
        self.visibles = [i for i, (titulo, cuerpo) in enumerate(ayuda.SECCIONES)
                         if not consulta or consulta in normalizar(titulo + " " + cuerpo)]
        self.lista.delete(0, "end")
        for i in self.visibles:
            self.lista.insert("end", ayuda.SECCIONES[i][0])
        if self.visibles:
            pos = self.visibles.index(anterior) if anterior in self.visibles else 0
            self.lista.selection_set(pos)
            self.lista.see(pos)
        self.mostrar()

    def mostrar(self):
        i = self._actual()
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        if i is None:
            self.txt.insert("end", "Ningún tema coincide con la búsqueda.")
        else:
            titulo, cuerpo = ayuda.SECCIONES[i]
            self.txt.insert("end", titulo + "\n", "titulo")
            for linea in cuerpo.strip().splitlines():
                if linea.startswith("## "):
                    self.txt.insert("end", linea[3:] + "\n", "sub")
                elif linea.startswith("• "):
                    self.txt.insert("end", linea + "\n", "item")
                else:
                    self.txt.insert("end", linea + "\n")
            self._resaltar()
        self.txt.configure(state="disabled")
        self.txt.yview_moveto(0)

    def _resaltar(self):
        """Marca en el texto lo que se está buscando."""
        consulta = self.v_buscar.get().strip()
        if not consulta:
            return
        inicio = "1.0"
        while True:
            pos = self.txt.search(consulta, inicio, stopindex="end", nocase=True)
            if not pos:
                break
            fin = f"{pos}+{len(consulta)}c"
            self.txt.tag_add("hallazgo", pos, fin)
            inicio = fin


class DialogoAcerca(tk.Toplevel):
    """Nombre, versión y datos del sistema y de tu base (útil para pedir ayuda)."""

    def __init__(self, padre, db):
        super().__init__(padre)
        p = padre.paleta
        self.title(f"Acerca de {APP_NOMBRE}")
        self.configure(background=p["fondo"])
        self.transient(padre)
        self.resizable(False, False)
        self.info = self.informacion(db)
        marco = ttk.Frame(self, padding=18)
        marco.pack(fill="both", expand=True)
        ttk.Label(marco, text=APP_NOMBRE, font=fuente(20, "bold")).pack(anchor="w")
        ttk.Label(marco, text=f"Versión {APP_VERSION}", style="Conv.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(marco, wraplength=480, justify="left",
                  text="Registro de escuchas de radio (MW · SW · FM) y directorio de frecuencias "
                       "VHF/UHF, con horarios de emisoras, informes de recepción y seguimiento de QSL."
                  ).pack(anchor="w")
        if APP_AUTOR:
            ttk.Label(marco, text=f"Autor: {APP_AUTOR}").pack(anchor="w", pady=(8, 0))
        caja = tk.Text(marco, width=64, height=len(self.info.splitlines()) + 2, wrap="word", relief="flat",
                       highlightthickness=1, font="TkFixedFont", background=p["campo"],
                       foreground=p["texto"], highlightbackground=p["borde"])
        caja.insert("1.0", self.info)
        caja.configure(state="disabled")
        caja.pack(fill="x", pady=(12, 0))
        ttk.Label(marco, wraplength=480, justify="left", style="Conv.TLabel",
                  text="Horarios de emisoras: EiBi (www.eibispace.de). Memorias de equipo: formato CHIRP. "
                       "Hecho con Python, SQLite y Tkinter."
                  ).pack(anchor="w", pady=(12, 0))
        botones = ttk.Frame(marco)
        botones.pack(fill="x", pady=(14, 0))
        ttk.Button(botones, text="Copiar información", command=self.copiar).pack(side="left")
        ttk.Button(botones, text="Guía de uso", command=self.abrir_guia).pack(side="left", padx=8)
        ttk.Button(botones, text="Cerrar", command=self.destroy).pack(side="right")
        self.lbl = ttk.Label(botones, text="", style="Aviso.TLabel")
        self.lbl.pack(side="right", padx=10)

    @staticmethod
    def informacion(db):
        ruta = Path(db.ruta)
        kb = ruta.stat().st_size / 1024 if ruta.exists() else 0
        return "\n".join((
            f"{APP_NOMBRE} {APP_VERSION}",
            f"Python {platform.python_version()}  ·  Tk {tk.TkVersion}  ·  SQLite {sqlite3.sqlite_version}",
            f"Sistema: {platform.system()} {platform.release()}",
            f"Base de datos: {ruta}  ({kb:,.0f} KB)",
            f"Escuchas: {db.contar('escuchas'):,}  ·  Frecuencias: {db.contar('frecuencias_vhf'):,}"
            f"  ·  Horarios EiBi: {db.contar('horarios'):,}",
            f"Respaldos: {ruta.parent / 'respaldos'}",
        ))

    def copiar(self):
        self.clipboard_clear()
        self.clipboard_append(self.info)
        self.lbl.config(text="Copiado.")

    def abrir_guia(self):
        self.master.mostrar_pagina("guia")
        self.destroy()


# ── Ventana de vista previa de la importación ────────────────────────────

class VentanaImportacion(tk.Toplevel):
    """Muestra el informe de una importación simulada y deja confirmar o cancelar."""

    def __init__(self, padre, ruta, informe, al_confirmar):
        super().__init__(padre)
        p = padre.paleta
        self.al_confirmar = al_confirmar
        self.title("Importar desde hoja de cálculo")
        self.geometry("780x580")
        self.configure(background=p["fondo"])
        self.transient(padre)

        ttk.Label(self, text=f"Archivo: {Path(ruta).name}   ·   Vista previa (aún no se guardó nada)",
                  padding=(10, 8)).pack(anchor="w")
        marco = ttk.Frame(self)
        marco.pack(fill="both", expand=True, padx=10)
        txt = tk.Text(marco, wrap="word", font="TkFixedFont", background=p["campo"], foreground=p["texto"],
                      insertbackground=p["texto"], relief="flat", highlightthickness=1,
                      highlightbackground=p["borde"])
        sb = ttk.Scrollbar(marco, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        txt.insert("1.0", informe.texto())
        txt.configure(state="disabled")

        botones = ttk.Frame(self, padding=10)
        botones.pack(fill="x")
        self.btn = ttk.Button(botones, text="Importar ahora", command=self._confirmar)
        self.btn.pack(side="right")
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        if not informe.hay_algo():
            self.btn.state(["disabled"])
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def _confirmar(self):
        self.btn.state(["disabled"])
        try:
            self.al_confirmar()
        except Exception as e:  # mostramos el problema en vez de cerrar en silencio
            messagebox.showerror("No se pudo importar", str(e), parent=self)
            self.btn.state(["!disabled"])
            return
        self.destroy()


# ── Inicio / panel de navegación ─────────────────────────────────────────

class PaginaInicio(ttk.Frame):
    """Resumen inicial del registro y accesos rápidos a los módulos."""
    def __init__(self, padre, db, abrir_modulo):
        super().__init__(padre, padding=22)
        self.db = db
        self.abrir_modulo = abrir_modulo
        ttk.Label(self, text="Resumen", font=fuente(18, "bold")).pack(anchor="w")
        ttk.Label(self, text="Actividad y estado de tu bitácora de radioescucha",
                  foreground="#bbbbbb").pack(anchor="w", pady=(2, 18))

        tarjetas = ttk.Frame(self)
        tarjetas.pack(fill="x", pady=(0, 18))
        self.metricas = {}
        for clave, titulo in (("escuchas", "Escuchas registradas"),
                              ("frecuencias", "Frecuencias guardadas"),
                              ("paises", "Países escuchados"),
                              ("emisoras", "Estaciones distintas"),
                              ("qsl", "Informes sin respuesta")):
            tarjeta = ttk.LabelFrame(tarjetas, text=titulo, padding=14)
            tarjeta.pack(side="left", fill="both", expand=True, padx=(0, 10))
            valor = ttk.Label(tarjeta, text="0", font=fuente(22, "bold"))
            valor.pack(anchor="w")
            self.metricas[clave] = valor

        acciones = ttk.LabelFrame(self, text="Acceso rápido", padding=14)
        acciones.pack(fill="x", pady=(0, 18))
        fila = ttk.Frame(acciones)
        fila.pack(fill="x")
        for texto, destino in (("＋  Registrar escucha", "ingreso"), ("◉  Ver escuchas", "escuchas"),
                               ("⌁  Frecuencias", "frecuencias"), ("◷  Horarios", "horarios")):
            ttk.Button(fila, text=texto,
                       command=lambda d=destino: self.abrir_modulo(d)).pack(side="left", padx=(0, 8))

        recientes = ttk.LabelFrame(self, text="Últimas escuchas", padding=10)
        recientes.pack(fill="both", expand=True)
        columnas = ("fecha", "hora", "banda", "frecuencia", "estacion", "pais")
        self.tree = ttk.Treeview(recientes, columns=columnas, show="headings", height=7)
        for col, titulo, ancho in (("fecha", "Fecha UTC", 105), ("hora", "Hora UTC", 75),
                                   ("banda", "Banda", 65), ("frecuencia", "Frecuencia", 110),
                                   ("estacion", "Estación", 240), ("pais", "País", 150)):
            self.tree.heading(col, text=titulo)
            self.tree.column(col, width=ancho, anchor="w")
        self.tree.pack(fill="both", expand=True)
        self.refrescar()

    def refrescar(self):
        con = self.db.con
        self.metricas["escuchas"].config(text=f"{con.execute('SELECT COUNT(*) FROM escuchas').fetchone()[0]:,}")
        self.metricas["frecuencias"].config(text=f"{con.execute('SELECT COUNT(*) FROM frecuencias_vhf').fetchone()[0]:,}")
        n_paises = con.execute("SELECT COUNT(DISTINCT pais) FROM escuchas WHERE COALESCE(pais, '') <> ''").fetchone()[0]
        n_emisoras = con.execute("SELECT COUNT(DISTINCT estacion) FROM escuchas WHERE COALESCE(estacion, '') <> ''").fetchone()[0]
        self.metricas["paises"].config(text=f"{n_paises:,}")
        self.metricas["emisoras"].config(text=f"{n_emisoras:,}")
        n_qsl = con.execute(
            "SELECT COUNT(*) FROM escuchas WHERE COALESCE(informe_enviado, '') <> '' "
            "AND COALESCE(qsl, '') <> 'Sí' AND COALESCE(qsl_fecha, '') = ''").fetchone()[0]
        self.metricas["qsl"].config(text=f"{n_qsl:,}")
        self.tree.delete(*self.tree.get_children())
        filas = con.execute("SELECT fecha_utc, hora_utc, banda, frecuencia_khz, estacion, pais "
                            "FROM escuchas ORDER BY fecha_utc DESC, hora_utc DESC, id DESC LIMIT 12").fetchall()
        for f in filas:
            self.tree.insert("", "end", values=(f["fecha_utc"], f["hora_utc"], f["banda"],
                                                   mostrar_frec(f["frecuencia_khz"], f["banda"]),
                                                   f["estacion"] or "", f["pais"] or ""))


# ── Ventana principal ────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NOMBRE} {APP_VERSION}")
        self.geometry("1240x780")
        self.minsize(1050, 650)
        self.db = BaseDatos()
        self.paleta = aplicar_tema(self)
        self.paginas = {}
        self.pagina_actual = None
        self.botones_nav = {}

        self._crear_menu()
        self._crear_estado()
        self._crear_estructura()
        self._crear_paginas()
        self.mostrar_pagina("inicio")
        self._actualizar_reloj()
        self.bind_all("<Control-s>", self._guardar_actual)
        self.bind_all("<F1>", lambda _e: self.mostrar_pagina("guia"))
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _crear_menu(self):
        barra = tk.Menu(self)
        self.config(menu=barra)
        archivo = tk.Menu(barra, tearoff=0)
        archivo.add_command(label="Importar desde Excel / ODS…", command=self.importar)
        archivo.add_command(label="Exportar todas las escuchas a CSV…", command=self.exportar_todo)
        archivo.add_command(label="Respaldar base de datos…", command=self.respaldar)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self._cerrar)
        barra.add_cascade(label="Archivo", menu=archivo)
        datos = tk.Menu(barra, tearoff=0)
        datos.add_command(label="Administrar catálogos…", command=self.administrar_catalogos)
        datos.add_command(label="Mis datos para informes…", command=self.mis_datos)
        datos.add_command(label="Importar horarios de EiBi…", command=self.importar_horarios)
        barra.add_cascade(label="Datos", menu=datos)
        ayuda_menu = tk.Menu(barra, tearoff=0)
        ayuda_menu.add_command(label="Guía de uso   (F1)", command=lambda: self.mostrar_pagina("guia"))
        ayuda_menu.add_command(label=f"Acerca de {APP_NOMBRE}…", command=self.acerca_de)
        barra.add_cascade(label="Ayuda", menu=ayuda_menu)
        p = self.paleta
        for m in (barra, archivo, datos, ayuda_menu):
            m.configure(background=p["panel"], foreground=p["texto"],
                        activebackground=p["acento"], activeforeground="#ffffff",
                        borderwidth=0)
        self.menus = [barra, archivo, datos, ayuda_menu]

    def _crear_estado(self):
        estado = ttk.Frame(self, padding=(10, 5))
        estado.pack(side="bottom", fill="x")
        ttk.Label(estado, anchor="w", text=f"Base de datos: {self.db.ruta}").pack(side="left")
        self.lbl_reloj = ttk.Label(estado, anchor="e", font=fuente(10, fija=True))
        self.lbl_reloj.pack(side="right")

    def _crear_estructura(self):
        p = self.paleta
        cuerpo = tk.Frame(self, bg=p["fondo"])
        cuerpo.pack(side="top", fill="both", expand=True)
        self.sidebar = tk.Frame(cuerpo, bg=p["panel"], width=218)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text="RadioLog", bg=p["panel"], fg=p["texto"],
                 font=fuente(19, "bold"), anchor="w").pack(fill="x", padx=18, pady=(22, 2))
        tk.Label(self.sidebar, text=f"RADIO LISTENING LOG  ·  v{APP_VERSION}", bg=p["panel"], fg=p["tenue"],
                 font=fuente(8), anchor="w").pack(fill="x", padx=19, pady=(0, 24))
        tk.Frame(self.sidebar, bg=p["borde"], height=1).pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(self.sidebar, text="ESPACIO DE TRABAJO", bg=p["panel"], fg=p["tenue"],
                 font=fuente(8, "bold"), anchor="w").pack(fill="x", padx=18, pady=(0, 7))
        for clave, etiqueta in (("inicio", "⌂   Inicio"), ("ingreso", "＋   Ingreso"),
                                ("escuchas", "◉   Escuchas"), ("frecuencias", "⌁   Frecuencias"),
                                ("horarios", "◷   Horarios"), ("estadisticas", "▤   Estadísticas"),
                                ("guia", "?   Guía")):
            b = tk.Button(self.sidebar, text=etiqueta, anchor="w", relief="flat", bd=0,
                          padx=17, pady=8, cursor="hand2", font=fuente(10),
                          command=lambda k=clave: self.mostrar_pagina(k))
            b.pack(fill="x", padx=9, pady=2)
            self.botones_nav[clave] = b
        tk.Frame(self.sidebar, bg=p["borde"], height=1).pack(fill="x", padx=14, pady=14)
        tk.Label(self.sidebar, text="ADMINISTRACIÓN", bg=p["panel"], fg=p["tenue"],
                 font=fuente(8, "bold"), anchor="w").pack(fill="x", padx=18, pady=(0, 7))
        tk.Button(self.sidebar, text="⚙   Catálogos", anchor="w", relief="flat", bd=0,
                  padx=17, pady=11, cursor="hand2", bg=p["panel"], fg=p["texto"],
                  activebackground=p["boton"], activeforeground=p["texto"],
                  command=self.administrar_catalogos).pack(fill="x", padx=9, pady=2)
        tk.Button(self.sidebar, text="⇧   Importar planilla", anchor="w", relief="flat", bd=0,
                  padx=17, pady=11, cursor="hand2", bg=p["panel"], fg=p["texto"],
                  activebackground=p["boton"], activeforeground=p["texto"],
                  command=self.importar).pack(fill="x", padx=9, pady=2)
        self.contenido = tk.Frame(cuerpo, bg=p["fondo"])
        self.contenido.pack(side="left", fill="both", expand=True)
        self.encabezado = tk.Frame(self.contenido, bg=p["fondo"])
        self.encabezado.pack(fill="x", padx=18, pady=(14, 0))
        self.lbl_titulo = ttk.Label(self.encabezado, text="Inicio", font=fuente(16, "bold"))
        self.lbl_titulo.pack(side="left")
        self.lbl_subtitulo = ttk.Label(self.encabezado, text="", foreground=p["tenue"])
        self.lbl_subtitulo.pack(side="left", padx=14, pady=(4, 0))
        self.host = ttk.Frame(self.contenido)
        self.host.pack(fill="both", expand=True, padx=10, pady=8)

    def _crear_paginas(self):
        self.paginas["inicio"] = PaginaInicio(self.host, self.db, self.mostrar_pagina)
        self.paginas["ingreso"] = PestanaEscuchas(self.host, self.db)
        self.paginas["escuchas"] = PestanaHistorial(self.host, self.db)
        self.paginas["frecuencias"] = PestanaVHF(self.host, self.db)
        self.paginas["horarios"] = PaginaHorarios(self.host, self.db)
        self.paginas["estadisticas"] = PaginaEstadisticas(self.host, self.db)
        self.paginas["guia"] = PaginaGuia(self.host, self.db)
        for pagina in self.paginas.values():
            pagina.pack_forget()
            if hasattr(pagina, "aplicar_colores"):
                pagina.aplicar_colores(self.paleta)

    def mostrar_pagina(self, clave):
        if clave not in self.paginas:
            return
        if self.pagina_actual is not None:
            self.paginas[self.pagina_actual].pack_forget()
        self.pagina_actual = clave
        pagina = self.paginas[clave]
        pagina.pack(fill="both", expand=True)
        titulos = {
            "inicio": ("Inicio", "Resumen general de RadioLog"),
            "ingreso": ("Ingreso de escucha", "Registra una escucha nueva · abajo, las últimas"),
            "escuchas": ("Escuchas", "Historial completo: filtra, ordena y exporta"),
            "frecuencias": ("Frecuencias", "Directorio de frecuencias y servicios"),
            "horarios": ("Horarios", "Qué emisoras están al aire (EiBi) · todo en UTC"),
            "estadisticas": ("Estadísticas", "Resumen de tu registro de escuchas"),
            "guia": ("Guía de uso", "Cómo usar RadioLog · busca por tema"),
        }
        titulo, subtitulo = titulos[clave]
        self.lbl_titulo.config(text=titulo)
        self.lbl_subtitulo.config(text=subtitulo)
        for k, boton in self.botones_nav.items():
            activo = k == clave
            boton.configure(bg=self.paleta["acento"] if activo else self.paleta["panel"],
                            fg="#ffffff" if activo else self.paleta["texto"],
                            activebackground=self.paleta["acento"],
                            activeforeground="#ffffff")
        if hasattr(pagina, "refrescar"):
            pagina.refrescar()

    def _actualizar_reloj(self):
        local = datetime.now()
        utc = datetime.now(timezone.utc)
        self.lbl_reloj.config(text=f"LOCAL {local:%Y-%m-%d %H:%M:%S}   ·   UTC {utc:%Y-%m-%d %H:%M:%S}")
        self.after(1000, self._actualizar_reloj)

    def administrar_catalogos(self, tabla=None):
        DialogoCatalogos(self, self.db, self._refrescar_catalogos, tabla)

    def editar_escucha(self, id_):
        self.paginas["ingreso"].cargar_por_id(id_)
        self.mostrar_pagina("ingreso")

    def escuchas_eliminadas(self, ids):
        ingreso = self.paginas["ingreso"]
        if ingreso.editando in ids:
            ingreso.limpiar()

    def abrir_horarios(self, khz=None, utc=None):
        self.paginas["horarios"].fijar(khz, utc)
        self.mostrar_pagina("horarios")

    def usar_en_ingreso(self, khz, estacion):
        self.mostrar_pagina("ingreso")
        self.paginas["ingreso"].rellenar_desde_horario(khz, estacion)

    def importar_horarios(self):
        self.mostrar_pagina("horarios")
        self.paginas["horarios"].importar()

    def mis_datos(self):
        DialogoMisDatos(self, self.db)

    def acerca_de(self):
        DialogoAcerca(self, self.db)

    def report_callback_exception(self, tipo, valor, traza):
        """Un error dentro de un botón o evento se muestra y se guarda (un .pyw no tiene consola)."""
        detalle = "".join(traceback.format_exception(tipo, valor, traza))
        try:
            with open(RAIZ / "radiolog_error.log", "a", encoding="utf-8") as f:
                f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{detalle}\n")
        except OSError:
            pass
        messagebox.showerror("Error inesperado",
                             f"{valor}\n\nEl detalle quedó en radiolog_error.log, junto al lanzador.",
                             parent=self)

    def respaldar(self):
        try:
            ruta = self.db.respaldar()
        except (OSError, sqlite3.Error) as e:
            messagebox.showerror("No se pudo respaldar", str(e), parent=self)
            return
        messagebox.showinfo("Respaldo creado", f"Copia de seguridad guardada en:\n{ruta}", parent=self)

    def exportar_todo(self):
        ruta = filedialog.asksaveasfilename(
            parent=self, title="Exportar todas las escuchas a CSV", defaultextension=".csv",
            initialfile=f"escuchas_{hoy()}.csv", filetypes=[("CSV", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            n = herramientas.exportar_escuchas_csv(
                ruta, self.db.listar("escuchas", "fecha_utc, hora_utc, id"))
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self)
            return
        messagebox.showinfo("Exportación terminada", f"{n} escuchas exportadas a:\n{ruta}", parent=self)

    def _refrescar_catalogos(self):
        for pagina in self.paginas.values():
            if hasattr(pagina, "refrescar"):
                pagina.refrescar()

    def importar(self):
        ruta = filedialog.askopenfilename(
            parent=self, title="Importar desde Excel / ODS",
            filetypes=[("Hojas de cálculo", "*.ods *.xlsx"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return
        try:
            from .importador import importar_archivo
            informe = importar_archivo(ruta, self.db, aplicar=False)
        except Exception as e:
            messagebox.showerror("No se pudo leer el archivo", str(e), parent=self)
            return
        VentanaImportacion(self, ruta, informe, lambda: self._aplicar_importacion(ruta))

    def _aplicar_importacion(self, ruta):
        from .importador import importar_archivo
        informe = importar_archivo(ruta, self.db, aplicar=True)
        self._refrescar_catalogos()
        messagebox.showinfo("Importación terminada", informe.resumen(), parent=self)

    def _guardar_actual(self, _evento=None):
        pagina = self.paginas.get(self.pagina_actual)
        if isinstance(pagina, PestanaCRUD):
            pagina.guardar()

    def _cerrar(self):
        self.db.cerrar()
        self.destroy()


def main():
    App().mainloop()
