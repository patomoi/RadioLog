#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de RadioLog. No necesitan Tk ni tu base real: cada prueba usa una base vacía
en memoria o en una carpeta temporal.

Cómo correrlas (desde la carpeta principal, donde está radiolog.pyw):
    python3 -m unittest discover -s tests -v        (en Windows: python en vez de python3)
"""
import csv
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import herramientas as h      # noqa: E402
from app import importador as imp      # noqa: E402
from app import nucleo as n            # noqa: E402


def escucha(db, **cambios):
    """Inserta una escucha de prueba; los argumentos pisan los valores por defecto."""
    valores = dict(fecha_utc="2026-01-01", hora_utc="10:00", banda="SW", frecuencia_khz=6150.0,
                   estacion="Radio X", pais="Chile")
    valores.update(cambios)
    return db.insertar("escuchas", valores)


# ══════════════════════════════════════════════════════════════════════════
class PruebasNucleo(unittest.TestCase):

    def test_frecuencias(self):
        self.assertEqual(n.a_khz("940", "MW"), 940)
        self.assertEqual(n.a_khz("98.1", "FM"), 98100.0)
        self.assertEqual(n.a_khz("87,5", "FM"), 87500.0)
        with self.assertRaises(ValueError) as e:
            n.a_khz("875", "FM")
        self.assertIn("87.5", str(e.exception))
        for texto, banda in (("abc", "MW"), ("100", "MW"), ("40000", "SW")):
            with self.assertRaises(ValueError):
                n.a_khz(texto, banda)

    def test_formato_de_numeros(self):
        self.assertEqual(n.fmt_num(11765.25), "11765.25")      # f"{v:g}" lo cortaría
        self.assertEqual(n.fmt_num(6150.0), "6150")
        self.assertEqual(n.fmt_mhz(154.28), "154.280")
        self.assertEqual(n.fmt_mhz(460.5125), "460.5125")
        self.assertEqual(n.mostrar_frec(98100.0, "FM"), "98.1 MHz")
        self.assertEqual(n.mostrar_frec(6150.0, "SW"), "6150 kHz")

    def test_frec_libre(self):
        self.assertEqual(n.frec_libre("98.1"), (98100.0, 60.0))
        self.assertEqual(n.frec_libre("6150"), (6150.0, 1.0))

    def test_horas_y_fechas(self):
        self.assertEqual(n.normalizar_hora("2305"), "23:05")
        self.assertEqual(n.normalizar_hora("5"), "00:05")
        self.assertEqual(n.normalizar_hora("23:05"), "23:05")
        for malo in ("24:00", "12345", "ab", "12:60"):
            with self.assertRaises(ValueError):
                n.normalizar_hora(malo)
        self.assertEqual(n.validar_fecha("2026-12-02"), "2026-12-02")
        with self.assertRaises(ValueError):
            n.validar_fecha("2026-13-01")

    def test_ida_y_vuelta_local_utc(self):
        self.assertEqual(n.a_local(*n.a_utc("2026-12-02", "23:05")), ("2026-12-02", "23:05"))

    def test_sinpo(self):
        self.assertEqual(n.validar_sinpo("45434"), "45434")
        self.assertEqual(n.validar_sinpo("454"), "454")
        self.assertEqual(n.validar_sinpo(""), "")
        for malo in ("4543", "65434", "abcde"):
            with self.assertRaises(ValueError):
                n.validar_sinpo(malo)

    def test_banda_de_metros(self):
        self.assertEqual(n.banda_metros(6150), "49m")
        self.assertEqual(n.banda_metros(9600), "31m")
        self.assertEqual(n.banda_metros(11765.25), "25m")
        self.assertEqual(n.banda_metros(1000), "")

    def test_orden_natural(self):
        self.assertEqual(sorted(["10", "9", "abc"], key=n.clave_natural), ["9", "10", "abc"])
        self.assertLess(n.clave_natural("98.1 MHz"), n.clave_natural("6150 kHz"))

    def test_parametros(self):
        self.assertEqual(n.lista_parametros("TG, CC; Slot, tg"), ["TG", "CC", "Slot"])
        self.assertEqual(n.leer_parametros('{"TG": "91"}'), {"TG": "91"})
        self.assertEqual(n.leer_parametros("basura"), {})
        self.assertEqual(n.fmt_parametros('{"TG": "91", "CC": "1"}'), "TG 91 · CC 1")

    def test_estado_qsl(self):
        base = {"qsl": "", "qsl_fecha": "", "informe_enviado": ""}
        self.assertEqual(n.estado_qsl(base), "")
        self.assertEqual(n.estado_qsl({**base, "informe_enviado": "2026-01-01"}), "Informe enviado")
        self.assertEqual(n.estado_qsl({**base, "qsl": "Sí"}), "QSL recibida")
        self.assertEqual(n.estado_qsl({**base, "qsl_fecha": "2026-02-01"}), "QSL recibida")


# ══════════════════════════════════════════════════════════════════════════
class PruebasBaseDatos(unittest.TestCase):

    def setUp(self):
        self.db = n.BaseDatos(":memory:")

    def test_catalogos_de_fabrica(self):
        self.assertIn("PL-660", self.db.nombres("radios"))
        self.assertEqual(self.db.parametros_modo("DMR"), ["TG", "CC", "Slot"])
        self.assertEqual(self.db.parametros_modo("FM"), [])

    def test_renombrar_y_duplicados(self):
        self.db.agregar_nombre("radios", "Nuevo")
        with self.assertRaises(ValueError):
            self.db.renombrar_nombre("radios", "Nuevo", "PL-660")
        self.db.renombrar_nombre("radios", "Nuevo", "Otro")
        self.assertIn("Otro", self.db.nombres("radios"))

    def test_sugerir_estacion(self):
        self.assertIsNone(self.db.sugerir_estacion("SW", 6150.0))
        escucha(self.db, idioma="Español")
        s = self.db.sugerir_estacion("SW", 6150.0)
        self.assertEqual((s["estacion"], s["pais"], s["idioma"]), ("Radio X", "Chile", "Español"))


# ══════════════════════════════════════════════════════════════════════════
class PruebasHorarios(unittest.TestCase):

    def test_dias(self):
        self.assertEqual(h.dias_activos("Mo-Fr"), {0, 1, 2, 3, 4})
        self.assertEqual(h.dias_activos("Sa"), {5})
        self.assertEqual(h.dias_activos("SaSu"), {5, 6})
        self.assertEqual(h.dias_activos("Mo,We"), {0, 2})
        self.assertEqual(h.dias_activos("Fr-Mo"), {4, 5, 6, 0})     # cruza el fin de semana
        self.assertIsNone(h.dias_activos(""))
        self.assertIsNone(h.dias_activos("irr"))

    def test_ventanas(self):
        self.assertTrue(h.en_ventana(60, 120, 90))
        self.assertFalse(h.en_ventana(60, 120, 120))
        self.assertTrue(h.en_ventana(1380, 60, 1400))      # cruza la medianoche
        self.assertTrue(h.en_ventana(1380, 60, 30))
        self.assertFalse(h.en_ventana(1380, 60, 600))

    def test_horas_eibi(self):
        self.assertEqual(h.minutos("2359"), 1439)
        self.assertEqual(h.minutos("2400"), 1440)
        for hora in ("0060", "1265", "2401", "2500", "12:30", "abc"):
            with self.subTest(hora=hora), self.assertRaises(ValueError):
                h.minutos(hora)
        self.assertEqual(h.fmt_hhmm(1440), "2400")
        self.assertEqual(h.fmt_hhmm(65), "0105")

    def test_codigos(self):
        self.assertEqual(h.pais_itu("CHL"), "Chile")
        self.assertEqual(h.pais_itu("ZZZ"), "ZZZ")
        self.assertEqual(h.idioma_eibi("S"), "Español")

    def test_importar_y_buscar(self):
        db = n.BaseDatos(":memory:")
        contenido = ("kHz:75;Time(UTC);Days;ITU;Station;Lng;Target;Remarks;P;Start;Stop\n"
                     "6150;0000-0100;;CHL;Radio Test;S;SAm;;;;\n"
                     "9600;2300-0100;Mo-Fr;D;DW;G;Eu;;;;\n"
                     "7000;0060-0100;;CHL;Hora inválida;S;SAm;;;;\n"
                     "7100;1200-1265;;CHL;Otra hora inválida;S;SAm;;;;\n"
                     "7200;2300-2400;;USA;Fin de día válido;E;NA;;;;\n"
                     "linea;rota\n")
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "sked.csv"
            ruta.write_text(contenido, encoding="utf-8")
            self.assertEqual(h.importar_eibi(db.con, ruta), (3, 2))
        con = db.con
        self.assertEqual(h.resumen_horarios(con)[0], 3)
        # texto por nombre de país y de idioma
        self.assertEqual(len(h.buscar_horarios(con, texto="chile")), 1)
        self.assertEqual(len(h.buscar_horarios(con, texto="español")), 1)
        # emisión Mo-Fr 23:00-01:00 (cruza la medianoche)
        tarde = 23 * 60 + 30
        self.assertEqual(len(h.buscar_horarios(con, 9600, minuto=tarde, dia=0)), 1)   # lunes 23:30
        self.assertEqual(len(h.buscar_horarios(con, 9600, minuto=tarde, dia=5)), 0)   # sábado 23:30
        self.assertEqual(len(h.buscar_horarios(con, 9600, minuto=30, dia=1)), 1)      # martes 00:30 (empezó el lunes)
        self.assertEqual(len(h.buscar_horarios(con, 9600, minuto=30, dia=0)), 0)      # lunes 00:30 (empezó el domingo)

    def test_archivo_que_no_es_eibi(self):
        db = n.BaseDatos(":memory:")
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "otro.csv"
            ruta.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                h.importar_eibi(db.con, ruta)


# ══════════════════════════════════════════════════════════════════════════
class PruebasHerramientas(unittest.TestCase):

    def setUp(self):
        self.db = n.BaseDatos(":memory:")

    def test_novedades(self):
        a = escucha(self.db, fecha_utc="2026-01-01", estacion="A", pais="Chile")
        b = escucha(self.db, fecha_utc="2026-01-02", estacion="A", pais="Chile")
        c = escucha(self.db, fecha_utc="2026-01-03", estacion="B", pais="Chile")
        d = escucha(self.db, fecha_utc="2026-01-04", estacion="C", pais="Perú")
        z = escucha(self.db, fecha_utc="", estacion="Z", pais="Chile")    # sin fecha: cuenta como la última
        m = h.novedades(self.db.con)
        self.assertEqual(m[a], "★ País y estación")
        self.assertNotIn(b, m)
        self.assertEqual(m[c], "★ Estación")
        self.assertEqual(m[d], "★ País y estación")
        self.assertEqual(m[z], "★ Estación")

    def test_aviso_al_guardar(self):
        escucha(self.db)
        base = {"banda": "SW", "frecuencia_khz": 6150.0, "estacion": "Radio X", "pais": "Chile"}
        aviso = h.aviso_guardado(self.db.con, base)
        self.assertIn("↺", aviso)
        self.assertNotIn("★", aviso)
        self.assertIn("★ Estación nueva", h.aviso_guardado(self.db.con, {**base, "estacion": "Otra"}))
        self.assertIn("★ País nuevo: Brasil", h.aviso_guardado(self.db.con, {**base, "pais": "Brasil"}))

    def test_informe(self):
        id_ = escucha(self.db, banda_m="49m", sinpo="45434", idioma="Español")
        fila = self.db.obtener("escuchas", id_)
        es = h.informe_recepcion(fila, {"nombre": "Ana", "qth": "Quilpué, Chile"}, "es")
        self.assertIn("Informe de recepción", es)
        self.assertIn("6150 kHz (49m)", es)
        self.assertIn("Intensidad de señal 4", es)
        self.assertIn("Quilpué, Chile", es)
        en = h.informe_recepcion(fila, {}, "en")
        self.assertIn("Reception report", en)
        self.assertIn("[your name]", en)           # lo que falta queda entre corchetes

    def test_sinpo_desglosado(self):
        self.assertTrue(h.desglose_sinpo("45434").startswith("Intensidad de señal 4, Interferencia 5"))
        self.assertEqual(h.desglose_sinpo("454"), "Intensidad de señal 4, Interferencia 5, Calidad general 4")
        self.assertEqual(h.desglose_sinpo("12"), "")

    def test_csv(self):
        escucha(self.db, estacion="=HYPERLINK(1)")
        escucha(self.db, banda="FM", frecuencia_khz=98100.0, estacion="Radio FM")
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "e.csv"
            cantidad = h.exportar_escuchas_csv(ruta, self.db.listar("escuchas", "id"))
            with open(ruta, newline="", encoding="utf-8-sig") as f:
                filas = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual(cantidad, 2)
        self.assertEqual(filas[0]["estacion"], "'=HYPERLINK(1)")   # Excel no lo ejecuta como fórmula
        self.assertEqual((filas[1]["frecuencia"], filas[1]["unidad"]), ("98,1", "MHz"))

    def test_chirp(self):
        base = dict(frecuencia_mhz=154.28, tono="88.5", servicio="Bomberos",
                    institucion="Bomberos 1ra Cia", ciudad="Valpo")
        self.db.insertar("frecuencias_vhf", {**base, "modo": "NFM"})
        self.db.insertar("frecuencias_vhf", {**base, "modo": "DMR"})
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "c.csv"
            resultado = h.exportar_chirp(ruta, self.db.listar("frecuencias_vhf", "id"))
            with open(ruta, newline="", encoding="utf-8") as f:
                filas = list(csv.DictReader(f))
        self.assertEqual(resultado, (1, 1))                 # el DMR se omite
        self.assertEqual(len(filas), 1)
        self.assertEqual((filas[0]["Name"], filas[0]["Frequency"], filas[0]["Duplex"], filas[0]["Tone"]),
                         ("BOMBEROS", "154.280000", "off", "Tone"))

    def test_estadisticas(self):
        self.assertEqual(h.reporte_estadisticas(self.db.con), "Todavía no hay escuchas registradas.")
        escucha(self.db, fecha_utc="")                      # sin fecha: no debe fallar
        texto = h.reporte_estadisticas(self.db.con)
        self.assertIn("RESUMEN", texto)
        self.assertIn("Escuchas registradas:  1", texto)


# ══════════════════════════════════════════════════════════════════════════
class PruebasImportador(unittest.TestCase):

    CONTENIDO = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
<office:body><office:spreadsheet><table:table table:name="LOG SW BC">
<table:table-row>
 <table:table-cell office:value-type="string"><text:p>Fecha</text:p></table:table-cell>
 <table:table-cell office:value-type="string"><text:p>Hora local</text:p></table:table-cell>
 <table:table-cell office:value-type="string"><text:p>Frec kHz</text:p></table:table-cell>
 <table:table-cell office:value-type="string"><text:p>Estación</text:p></table:table-cell>
</table:table-row>
<table:table-row>
 <table:table-cell office:value-type="date" office:date-value="2026-01-05"/>
 <table:table-cell office:value-type="string"><text:p>23:05</text:p></table:table-cell>
 <table:table-cell office:value-type="float" office:value="6150"/>
 <table:table-cell office:value-type="string"><text:p>Radio Test</text:p></table:table-cell>
</table:table-row>
</table:table></office:spreadsheet></office:body></office:document-content>
"""

    def test_no_necesita_tk(self):
        """Regresión: el importador no debe arrastrar tkinter (corre en la terminal sin Tk)."""
        r = subprocess.run([sys.executable, "-c",
                            "import sys; import app.importador; sys.exit(int('tkinter' in sys.modules))"],
                           cwd=RAIZ)
        self.assertEqual(r.returncode, 0)

    def test_limpieza_de_valores(self):
        self.assertEqual(imp._frecuencia(875, "FM"), (87500.0, True))     # 875 -> 87.5 MHz
        self.assertEqual(imp._frecuencia(6150.0, "SW"), (6150.0, False))
        self.assertEqual(imp._frecuencia(11765.25, "SW"), (11765.25, False))
        self.assertEqual(imp._frecuencia(15428.125, "SW"), (15428.125, False))
        with self.assertRaises(ValueError):
            imp._frecuencia(None, "MW")
        self.assertEqual(imp._hora(2300), "23:00")
        self.assertEqual(imp._hora(0.9583, True), "23:00")                # fracción de día
        self.assertEqual(imp._si_no("si"), "Sí")

    def test_emisoras_locales(self):
        r = imp._emisoras_locales([(1, ["940 kHz", "Radio Valentín Letelier [m 26]"]),
                                   (2, ["98.1 MHz", "Radio FM"])])
        self.assertEqual((r[0]["banda"], r[0]["frecuencia_khz"], r[0]["estacion"]),
                         ("MW", 940.0, "Radio Valentín Letelier"))
        self.assertEqual((r[1]["banda"], r[1]["frecuencia_khz"]), ("FM", 98100.0))

    def test_importar_ods_dos_veces(self):
        with tempfile.TemporaryDirectory() as t:
            ods = Path(t) / "planilla.ods"
            with zipfile.ZipFile(ods, "w") as z:
                z.writestr("content.xml", self.CONTENIDO)
            db = n.BaseDatos(Path(t) / "prueba.db")
            try:
                previa = imp.importar_archivo(ods, db, aplicar=False)
                self.assertEqual(len(previa.registros), 1)
                self.assertEqual(db.contar("escuchas"), 0)               # la vista previa no guarda

                real = imp.importar_archivo(ods, db, aplicar=True)
                self.assertTrue(real.aplicado)
                self.assertEqual(db.contar("escuchas"), 1)
                fila = db.listar("escuchas", "id")[0]
                self.assertEqual((fila["banda"], fila["frecuencia_khz"], fila["estacion"]),
                                 ("SW", 6150.0, "Radio Test"))
                self.assertEqual(fila["banda_m"], "49m")

                otra = imp.importar_archivo(ods, db, aplicar=True)       # misma planilla otra vez
                self.assertEqual(len(otra.registros), 0)
                self.assertEqual(otra.hojas["LOG SW BC"]["repetidas"], 1)
                self.assertEqual(db.contar("escuchas"), 1)
            finally:
                db.cerrar()

    def test_duplicados_dentro_de_la_misma_planilla(self):
        fila = ("<table:table-row>\n"
                " <table:table-cell office:value-type=\"date\" office:date-value=\"2026-01-05\"/>\n"
                " <table:table-cell office:value-type=\"string\"><text:p>23:05</text:p></table:table-cell>\n"
                " <table:table-cell office:value-type=\"float\" office:value=\"6150\"/>\n"
                " <table:table-cell office:value-type=\"string\"><text:p>Radio Test</text:p></table:table-cell>\n"
                "</table:table-row>\n")
        contenido = self.CONTENIDO.replace("</table:table></office:spreadsheet>",
                                           fila + "</table:table></office:spreadsheet>")
        with tempfile.TemporaryDirectory() as t:
            ods = Path(t) / "duplicados.ods"
            with zipfile.ZipFile(ods, "w") as z:
                z.writestr("content.xml", contenido)
            db = n.BaseDatos(Path(t) / "prueba.db")
            try:
                informe = imp.importar_archivo(ods, db, aplicar=False)
                self.assertEqual(len(informe.registros), 1)
                self.assertEqual(informe.hojas["LOG SW BC"]["repetidas"], 1)
            finally:
                db.cerrar()

    def test_importacion_completa_se_revierte_si_falla_un_catalogo(self):
        contenido = self.CONTENIDO.replace(
            "</table:table-cell>\n</table:table-row>\n</table:table></office:spreadsheet>",
            "</table:table-cell>\n"
            " <table:table-cell office:value-type=\"string\"><text:p>Falla</text:p></table:table-cell>\n"
            "</table:table-row>\n</table:table></office:spreadsheet>", 1)
        contenido = contenido.replace(
            "<text:p>Estación</text:p></table:table-cell>",
            "<text:p>Estación</text:p></table:table-cell>\n"
            " <table:table-cell office:value-type=\"string\"><text:p>Radio</text:p></table:table-cell>", 1)
        with tempfile.TemporaryDirectory() as t:
            ods = Path(t) / "fallo.ods"
            with zipfile.ZipFile(ods, "w") as z:
                z.writestr("content.xml", contenido)
            db = n.BaseDatos(Path(t) / "prueba.db")
            try:
                db.con.execute("CREATE TRIGGER falla_radio BEFORE INSERT ON radios "
                               "WHEN NEW.nombre = 'Falla' BEGIN SELECT RAISE(ABORT, 'fallo de prueba'); END")
                db.con.commit()
                with self.assertRaises(Exception):
                    imp.importar_archivo(ods, db, aplicar=True)
                self.assertEqual(db.contar("escuchas"), 0)
                self.assertNotIn("Falla", db.nombres("radios"))
            finally:
                db.cerrar()


if __name__ == "__main__":
    unittest.main()
