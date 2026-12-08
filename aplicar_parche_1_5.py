#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parche RadioLog 1.4 -> 1.5

Uso: copia este archivo a la carpeta principal (donde está radiolog.pyw) y ejecútalo:
    py aplicar_parche_1_5.py        (en Linux: python3 aplicar_parche_1_5.py)

REQUISITO: tener aplicado el parche 1.4 (la versión que muestra «Acerca de» debe ser 1.4).

Qué hace:
  1. La importación desde Excel / ODS sale de la ventana (menú, barra lateral y vista previa).
     app/importador.py se queda como herramienta de terminal; guía y README lo explican.
  2. Catálogos iniciales neutros (receptores, antenas y servicios VHF). Tus listas actuales
     no cambian: los catálogos solo se siembran cuando están vacíos.
  3. La base guarda la versión de su estructura (PRAGMA user_version) y se niega a abrirse
     con un programa más antiguo que el que la creó.
  4. Respaldo automático al cerrar: como máximo uno por semana, se conservan los 10 últimos
     (carpeta respaldos/, prefijo radiolog_auto_). No toca los respaldos manuales.

Es seguro: primero comprueba que cada cambio encaja exactamente una vez; si algo no coincide,
no toca ningún archivo. Antes de escribir deja una copia .bak de cada archivo. Los cambios del
README son opcionales: si no coinciden se avisa y se siguen aplicando los demás.
"""
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


# ══════════════════════════════════════════════════════════════════════════
#  Operaciones: ("r", viejo, nuevo)  reemplaza un texto que aparece exactamente una vez
#               ("e", inicio, fin, nuevo)  reemplaza lo que hay desde `inicio` hasta
#                                           justo antes de `fin` (ambos únicos)
# ══════════════════════════════════════════════════════════════════════════

NUCLEO_METODO_AUTO = '''    def respaldar_auto(self, cada_dias=7, conservar=10):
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
'''

NUCLEO_GUARDIA = '''        self.con.row_factory = sqlite3.Row
        version = self.con.execute("PRAGMA user_version").fetchone()[0]
        if version > VERSION_ESQUEMA:
            self.con.close()
            raise RuntimeError("Esta base de datos fue creada con una versión más nueva de RadioLog "
                               f"(estructura {version}; este programa conoce hasta la {VERSION_ESQUEMA}). "
                               "Actualiza RadioLog antes de abrirla.")
        self.con.executescript(ESQUEMA)
'''

CIERRE_VIEJO = '''    def _cerrar(self):
        self.db.cerrar()
        self.destroy()
'''
CIERRE_NUEVO = '''    def _cerrar(self):
        try:
            self.db.respaldar_auto()      # un respaldo semanal; si falla, no impide cerrar
        except (OSError, sqlite3.Error):
            pass
        self.db.cerrar()
        self.destroy()
'''

README_SECCION = '''## Importar una planilla (herramienta de terminal)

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

'''

AYUDA_IMPORTAR = '''## Importar una planilla (solo por terminal)
RadioLog ya no ofrece la importación en la ventana: sirvió para traspasar un libro con un formato fijo (hojas LOG MW, LOG SW BC, LOG SW HAM y LOG FM BC). Si tienes ese formato, desde la carpeta principal: python3 -m app.importador archivo.ods muestra una vista previa, y con --aplicar importa de verdad (se crea un respaldo antes). Los .xlsx necesitan la biblioteca openpyxl (pip install openpyxl); los .ods no.

'''

AYUDA_NOVEDADES = '''("Novedades por versión", """
## 1.5
• La importación desde Excel / ODS ya no está en la ventana: un usuario nuevo empieza con la base vacía. El importador sigue disponible por terminal (python3 -m app.importador).
• Los catálogos iniciales (receptores, antenas y servicios VHF) son neutros; tus listas actuales no cambian.
• Respaldo automático al cerrar el programa (como máximo uno por semana; se conservan los 10 últimos).
• La base guarda la versión de su estructura: una base creada por una versión más nueva ya no se abre con una más antigua.

## 1.4
'''

CAMBIOS = {
    "app/nucleo.py": [
        ("r", "import sqlite3\nimport unicodedata\n", "import sqlite3\nimport time\nimport unicodedata\n"),
        ("r", 'RADIOS_INICIALES = ("PL-660", "PL-330", "MiniATS", "ATS20", "RTL-SDR", "SDRPlay", "UVK5")\n',
              'RADIOS_INICIALES = ("Receptor portátil", "Receptor de sobremesa", "SDR", "Transceptor")\n'),
        ("r", 'ANTENAS_INICIALES = ("MLA-30", "Telescópica", "Hilo largo", "YouLoop", "V Externa", "V ⅝ Dual", "Dipolo")\n',
              'ANTENAS_INICIALES = ("Telescópica", "Hilo largo", "Dipolo", "Loop", "Vertical", "Activa")\n'),
        ("r", '    "Bomberos", "Ambulancia / SAMU", "Carabineros", "PDI", "Marina",\n'
              '    "Aeronáutico", "Radioaficionados", "Seguridad", "Municipal", "Otro",\n',
              '    "Bomberos", "Ambulancia / Emergencias", "Policía", "Marina",\n'
              '    "Aeronáutico", "Radioaficionados", "Seguridad", "Municipal", "Otro",\n'),
        ("r", 'ESQUEMA = """\n',
              'VERSION_ESQUEMA = 4   # sube este número cuando cambie la estructura de la base\n\nESQUEMA = """\n'),
        ("r", "        self.con.row_factory = sqlite3.Row\n        self.con.executescript(ESQUEMA)\n", NUCLEO_GUARDIA),
        ("r", '                self.con.execute(f"ALTER TABLE horarios ADD COLUMN {nueva} TEXT")\n',
              '                self.con.execute(f"ALTER TABLE horarios ADD COLUMN {nueva} TEXT")\n'
              '        self.con.execute(f"PRAGMA user_version = {VERSION_ESQUEMA}")\n'),
        ("r", '    def respaldar(self):\n', '    def respaldar(self, prefijo="radiolog_respaldo"):\n'),
        ("r", 'ruta = carpeta / f"radiolog_respaldo_{datetime.now():%Y%m%d_%H%M%S}.db"',
              'ruta = carpeta / f"{prefijo}_{datetime.now():%Y%m%d_%H%M%S}.db"'),
        ("r", "    def parametros_modo(self, modo):\n", NUCLEO_METODO_AUTO),
    ],
    "app/radiolog.py": [
        ("r", '        archivo.add_command(label="Importar desde Excel / ODS…", command=self.importar)\n', ""),
        ("r", '        tk.Button(self.sidebar, text="⇧   Importar planilla", anchor="w", relief="flat", bd=0,\n'
              '                  padx=17, pady=11, cursor="hand2", bg=p["panel"], fg=p["texto"],\n'
              '                  activebackground=p["boton"], activeforeground=p["texto"],\n'
              '                  command=self.importar).pack(fill="x", padx=9, pady=2)\n', ""),
        ("e", "# ── Ventana de vista previa de la importación", "# ── Inicio / panel de navegación", ""),
        ("e", '    def importar(self):\n        ruta = filedialog.askopenfilename(\n'
              '            parent=self, title="Importar desde Excel / ODS",',
              "    def _guardar_actual(self, _evento=None):\n", ""),
        ("r", CIERRE_VIEJO, CIERRE_NUEVO),
    ],
    "app/ayuda.py": [
        ("r", '("Importar, exportar y respaldar", """', '("Exportar y respaldar", """'),
        ("e", "## Importar tu planilla\n", "## Exportar\n", AYUDA_IMPORTAR),
        ("r", "Para restaurar, cierra RadioLog y reemplaza radiolog.db por la copia.",
              "Para restaurar, cierra RadioLog y reemplaza radiolog.db por la copia. Además, al cerrar "
              "RadioLog se crea solo un respaldo automático (como máximo uno por semana; se conservan los "
              "10 últimos, con el prefijo radiolog_auto_ en la carpeta respaldos/)."),
        ("e", "## Importar un .xlsx falla\n", "## La hora local está mal\n", ""),
        ("r", "• Catálogos e Importar planilla: administración de listas y carga desde Excel/ODS.",
              "• Catálogos: administración de las listas desplegables."),
        ("r", "• respaldos/: copias de seguridad que crea Archivo > Respaldar base de datos y la importación.",
              "• respaldos/: copias de seguridad: las que creas con Archivo > Respaldar base de datos y una "
              "automática semanal que se crea al cerrar el programa."),
        ("r", '("Novedades por versión", """\n## 1.4\n', AYUDA_NOVEDADES),
    ],
    "app/__init__.py": [
        ("r", 'APP_VERSION = "1.4"', 'APP_VERSION = "1.5"'),
    ],
    "tests/test_radiolog.py": [
        ("r", 'self.assertIn("PL-660", self.db.nombres("radios"))', 'self.assertIn("SDR", self.db.nombres("radios"))'),
        ("r", 'self.db.renombrar_nombre("radios", "Nuevo", "PL-660")', 'self.db.renombrar_nombre("radios", "Nuevo", "SDR")'),
    ],
}

OPCIONALES = {
    "README.md": [
        ("r", "- **Importación** desde planillas Excel / ODS, con vista previa y respaldo automático antes de importar.\n", ""),
        ("e", "## Importar una planilla\n", "## Créditos\n", README_SECCION),
        ("r", "  importador.py       importación desde Excel / ODS",
              "  importador.py       importación por terminal desde Excel / ODS (opcional)"),
    ],
}


def aplicar(texto, ops, nombre):
    for i, op in enumerate(ops, 1):
        if op[0] == "r":
            _, viejo, nuevo = op
            n = texto.count(viejo)
            if n != 1:
                raise ValueError(f"{nombre}, cambio {i}: esperaba 1 coincidencia y hay {n}")
            texto = texto.replace(viejo, nuevo)
        else:
            _, ini, fin, nuevo = op
            if texto.count(ini) != 1 or texto.count(fin) != 1:
                raise ValueError(f"{nombre}, cambio {i}: los marcadores deben aparecer una vez "
                                 f"({texto.count(ini)} y {texto.count(fin)})")
            a, b = texto.index(ini), texto.index(fin)
            if b < a:
                raise ValueError(f"{nombre}, cambio {i}: marcadores en orden inesperado")
            texto = texto[:a] + nuevo + texto[b:]
    return texto


def main():
    version = RAIZ / "app" / "__init__.py"
    if not version.exists():
        sys.exit("No encuentro app/__init__.py. Ejecuta el parche en la carpeta principal de RadioLog.")
    if 'APP_VERSION = "1.4"' not in version.read_text(encoding="utf-8"):
        sys.exit("Este parche parte de la versión 1.4. Aplica primero aplicar_parche_1_4.py "
                 "(o revisa que app/__init__.py diga 1.4). No se modificó nada.")
    nuevos, avisos = {}, []
    for ruta, ops in CAMBIOS.items():
        archivo = RAIZ / ruta
        if not archivo.exists():
            sys.exit(f"No encuentro {ruta}. No se modificó nada.")
        try:
            nuevos[archivo] = aplicar(archivo.read_text(encoding="utf-8"), ops, ruta)
        except ValueError as e:
            sys.exit(f"{e}. ¿Ya aplicaste el parche o editaste ese trozo? No se modificó nada.")
    for ruta, ops in OPCIONALES.items():
        archivo = RAIZ / ruta
        if not archivo.exists():
            avisos.append(f"{ruta}: no existe, se omite.")
            continue
        try:
            nuevos[archivo] = aplicar(archivo.read_text(encoding="utf-8"), ops, ruta)
        except ValueError as e:
            avisos.append(f"{e}. Se omite; edítalo a mano.")
    for archivo, texto in nuevos.items():
        shutil.copy2(archivo, archivo.with_name(archivo.name + ".bak"))
        archivo.write_text(texto, encoding="utf-8", newline="")
        print(f"Actualizado: {archivo.relative_to(RAIZ)}  (copia: {archivo.name}.bak)")
    for a in avisos:
        print("Aviso:", a)
    print("\nListo: RadioLog 1.5. Corre las pruebas: py -m unittest discover -s tests -v")


if __name__ == "__main__":
    main()
