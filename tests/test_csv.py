#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de la importación y exportación de escuchas en CSV (RadioLog 1.6).
    py -m unittest discover -s tests -v
"""
import csv
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import herramientas as h      # noqa: E402
from app import nucleo as n            # noqa: E402

CABECERA = "banda;frecuencia;estacion;fecha_utc;hora_utc"


def con_local(**v):
    """Valores de una escucha con su hora local calculada, como los deja el formulario."""
    if v.get("fecha_utc") and v.get("hora_utc"):
        v["fecha_local"], v["hora_local"] = n.a_local(v["fecha_utc"], v["hora_utc"])
    return v


ESCUCHAS = [
    con_local(fecha_utc="2026-01-05", hora_utc="23:05", banda="SW", banda_m="49m", frecuencia_khz=6150.0,
              estacion="Radio Prueba", pais="Chile", idioma="Español", sitio_tx="Santiago", tipo="Broadcast",
              modo="AM", sinpo="45434", radio="SDR", antena="Dipolo", sfi=120.5, k=2.0, a=8.0, qsl="Sí",
              informe_enviado="2026-01-20", qsl_fecha="2026-02-01",
              notas='línea 1\nlínea 2; con "comillas", y coma'),
    con_local(fecha_utc="2026-01-06", hora_utc="01:30", banda="FM", frecuencia_khz=98100.0,
              estacion="Radio FM", pais="Chile", modo="FM", tipo="FM Local", rds="Sí"),
    con_local(fecha_utc="2026-01-07", hora_utc="10:00", banda="MW", frecuencia_khz=940.0,
              estacion="Radio AM", pais="Chile", qsl="No"),
    con_local(fecha_utc="2026-01-08", hora_utc="11:11", banda="SW", banda_m="31m", frecuencia_khz=9600.5,
              estacion="=HYPERLINK(1)", notas="-5 dB de señal"),
    dict(fecha_utc="", hora_utc="", banda="MW", frecuencia_khz=1000.0, estacion="Sin fecha"),
]
CAMPOS = ("fecha_utc", "hora_utc", "fecha_local", "hora_local", "banda", "banda_m", "frecuencia_khz",
          "estacion", "pais", "idioma", "sitio_tx", "tipo", "modo", "sinpo", "radio", "antena", "sfi", "k",
          "a", "rds", "qsl", "informe_enviado", "qsl_fecha", "notas")


def normal(v):
    return "" if v is None else v


class PruebasCSV(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = n.BaseDatos(Path(self.dir.name) / "a.db")
        self.addCleanup(self.db.cerrar)

    def archivo(self, texto, nombre="x.csv", codificacion="utf-8"):
        ruta = Path(self.dir.name) / nombre
        ruta.write_bytes(texto.encode(codificacion))
        return ruta

    def leer(self, texto, **kw):
        return h.leer_csv_escuchas(self.archivo(texto, **kw), self.db.con)

    def registro(self, texto):
        inf = self.leer(texto)
        self.assertEqual(inf.errores, [], inf.errores)
        self.assertEqual(len(inf.registros), 1)
        return inf.registros[0]

    # --- ida y vuelta ---
    def test_ida_y_vuelta_sin_perdida(self):
        for e in ESCUCHAS:
            self.db.insertar("escuchas", e)
        ruta = Path(self.dir.name) / "salida.csv"
        h.exportar_escuchas_csv(ruta, self.db.listar("escuchas", "id"))

        otra = n.BaseDatos(Path(self.dir.name) / "b.db")
        self.addCleanup(otra.cerrar)
        inf = h.leer_csv_escuchas(ruta, otra.con)
        self.assertEqual((len(inf.registros), inf.errores, inf.repetidas), (5, [], 0))
        self.assertEqual(h.aplicar_importacion_csv(otra, inf), 5)

        def clave(f):
            return (f["fecha_utc"], f["hora_utc"], f["frecuencia_khz"], f["estacion"])

        antes = sorted(self.db.listar("escuchas", "id"), key=clave)
        despues = sorted(otra.listar("escuchas", "id"), key=clave)
        for a, b in zip(antes, despues):
            for c in CAMPOS:
                self.assertEqual(normal(a[c]), normal(b[c]), f"{c} en {a['estacion']}")

    def test_reimportar_el_mismo_archivo_no_duplica(self):
        for e in ESCUCHAS:
            self.db.insertar("escuchas", e)
        ruta = Path(self.dir.name) / "salida.csv"
        h.exportar_escuchas_csv(ruta, self.db.listar("escuchas", "id"))
        inf = h.leer_csv_escuchas(ruta, self.db.con)
        self.assertEqual((len(inf.registros), inf.repetidas), (0, 5))
        self.assertEqual(h.aplicar_importacion_csv(self.db, inf), 0)
        self.assertEqual(self.db.contar("escuchas"), 5)

    # --- vista previa y aplicación ---
    def test_vista_previa_no_escribe_y_aplicar_hace_respaldo(self):
        inf = self.leer(CABECERA + "\nSW;6150;Radio A;2026-01-05;23:05\n")
        self.assertEqual(self.db.contar("escuchas"), 0)
        self.assertIn("por importar", inf.texto())
        self.assertEqual(h.aplicar_importacion_csv(self.db, inf), 1)
        self.assertEqual(self.db.contar("escuchas"), 1)
        self.assertTrue(Path(inf.respaldo).exists())
        self.assertIn("importadas", inf.texto())

    def test_aplicar_es_todo_o_nada(self):
        inf = self.leer(CABECERA + ";radio\nSW;6150;Radio A;2026-01-05;23:05;Receptor Falla\n")
        self.db.con.execute("CREATE TRIGGER falla BEFORE INSERT ON radios "
                            "WHEN NEW.nombre = 'Receptor Falla' BEGIN SELECT RAISE(ABORT, 'prueba'); END")
        self.db.con.commit()
        with self.assertRaises(sqlite3.Error):
            h.aplicar_importacion_csv(self.db, inf)
        self.assertEqual(self.db.contar("escuchas"), 0)
        self.assertNotIn("Receptor Falla", self.db.nombres("radios"))

    # --- formato del archivo ---
    def test_separadores_y_decimales(self):
        coma = self.registro("banda,frecuencia,estacion,sfi\nSW,6150.5,Radio A,120.5\n")
        self.assertEqual((coma["frecuencia_khz"], coma["sfi"]), (6150.5, 120.5))
        punto_y_coma = self.registro("banda;frecuencia;estacion;sfi\nSW;6150,5;Radio A;120,5\n")
        self.assertEqual((punto_y_coma["frecuencia_khz"], punto_y_coma["sfi"]), (6150.5, 120.5))
        tab = self.registro("banda\tfrecuencia\testacion\nFM\t98,1\tRadio FM\n")
        self.assertEqual(tab["frecuencia_khz"], 98100.0)

    def test_unidades(self):
        casos = (("FM", "98,1", "MHz", 98100.0), ("FM", "98100", "kHz", 98100.0),
                 ("SW", "6,15", "MHz", 6150.0), ("SW", "6150", "kHz", 6150.0), ("FM", "98.1", "", 98100.0),
                 ("MW", "940", "", 940.0))
        for banda, frec, unidad, esperado in casos:
            with self.subTest(banda=banda, frec=frec, unidad=unidad):
                reg = self.registro(f"banda;frecuencia;unidad\n{banda};{frec};{unidad}\n")
                self.assertEqual(reg["frecuencia_khz"], esperado)

    def test_codificaciones(self):
        texto = CABECERA + "\nSW;6150;Radio Ñandú;2026-01-05;23:05\n"
        for codificacion, esperada in (("utf-8", "UTF-8"), ("utf-8-sig", "UTF-8"), ("latin-1", "Latin-1")):
            with self.subTest(codificacion):
                inf = self.leer(texto, codificacion=codificacion)
                self.assertEqual(inf.codificacion, esperada)
                self.assertEqual(inf.registros[0]["estacion"], "Radio Ñandú")

    def test_apostrofo_de_la_exportacion(self):
        reg = self.registro("banda;frecuencia;estacion;notas\nSW;6150;'=SUMA(1);'-5 dB\n")
        self.assertEqual((reg["estacion"], reg["notas"]), ("=SUMA(1)", "-5 dB"))
        self.assertEqual(self.registro("banda;frecuencia;estacion\nSW;6150;'normal\n")["estacion"], "'normal")

    # --- fechas y horas ---
    def test_formatos_de_fecha_y_hora(self):
        for fecha in ("2026-01-05", "2026/01/05", "05/01/2026", "05-01-2026", "5/1/2026"):
            with self.subTest(fecha):
                self.assertEqual(self.registro(f"{CABECERA}\nSW;6150;X;{fecha};10:00\n")["fecha_utc"], "2026-01-05")
        for hora in ("2305", "23:05", "23:05:41"):
            with self.subTest(hora):
                self.assertEqual(self.registro(f"{CABECERA}\nSW;6150;X;2026-01-05;{hora}\n")["hora_utc"], "23:05")

    def test_aviso_de_fechas_con_el_dia_primero(self):
        inf = self.leer(f"{CABECERA}\nSW;6150;A;05/01/2026;10:00\nSW;6151;B;2026-01-05;10:00\n")
        self.assertEqual(inf.dia_primero, 1)
        self.assertIn("día primero", inf.texto())

    def test_hora_local_sin_utc_y_utc_sin_local(self):
        loc = self.registro("banda;frecuencia;fecha_local;hora_local\nSW;6150;2026-01-05;23:05\n")
        self.assertEqual((loc["fecha_utc"], loc["hora_utc"]), n.a_utc("2026-01-05", "23:05"))
        utc = self.registro("banda;frecuencia;fecha_utc;hora_utc\nSW;6150;2026-01-05;23:05\n")
        self.assertEqual((utc["fecha_local"], utc["hora_local"]), n.a_local("2026-01-05", "23:05"))

    def test_escucha_sin_fecha(self):
        reg = self.registro("banda;frecuencia\nMW;1000\n")
        self.assertEqual((reg["fecha_utc"], reg["hora_utc"]), ("", ""))
        self.assertEqual(h.aplicar_importacion_csv(self.db, self.leer("banda;frecuencia\nMW;1000\n")), 1)

    # --- errores ---
    def test_errores_por_fila_y_el_resto_se_importa(self):
        inf = self.leer("banda;frecuencia;estacion;sinpo;k;fecha_utc\n"
                        "SW;6150;Buena;45434;2;2026-01-05\n"       # fila 2: correcta
                        "XX;6150;Banda mala;;;\n"                  # fila 3
                        "FM;875;Sin punto;;;\n"                    # fila 4
                        "SW;6150;SINPO malo;999;;\n"               # fila 5
                        "SW;6150;K alto;;10;\n"                    # fila 6
                        "SW;6150;Fecha mala;;;31/02/2026\n")       # fila 7
        self.assertEqual(len(inf.registros), 1)
        self.assertEqual([f for f, _ in inf.errores], [3, 4, 5, 6, 7])
        self.assertIn("banda", inf.errores[0][1])
        self.assertIn("87.5", inf.errores[1][1])
        self.assertIn("ERRORES", inf.texto())

    def test_faltan_columnas_obligatorias(self):
        with self.assertRaises(ValueError) as e:
            self.leer("estacion;pais\nRadio A;Chile\n")
        self.assertIn("banda", str(e.exception))
        self.assertIn("frecuencia", str(e.exception))

    def test_archivo_vacio(self):
        with self.assertRaises(ValueError):
            self.leer("  \n")

    def test_columnas_ignoradas(self):
        inf = self.leer("banda;frecuencia;Color favorito\nSW;6150;azul\n")
        self.assertEqual(inf.ignoradas, ["Color favorito"])
        self.assertEqual(len(inf.registros), 1)
        self.assertIn("IGNORADAS", inf.texto())

    # --- catálogos ---
    def test_catalogos_nuevos(self):
        inf = self.leer("banda;frecuencia;radio;antena;idioma\nSW;6150;Receptor Nuevo;Antena Z;Klingon\n"
                        "SW;6151;SDR;Antena Z;Klingon\n")
        self.assertEqual(inf.nuevos["radios"], ["Receptor Nuevo"])         # «SDR» ya existe
        self.assertEqual(inf.nuevos["antenas"], ["Antena Z"])
        h.aplicar_importacion_csv(self.db, inf)
        self.assertIn("Receptor Nuevo", self.db.nombres("radios"))
        self.assertIn("Klingon", self.db.nombres("idiomas"))
        self.assertEqual(self.db.nombres("antenas").count("Antena Z"), 1)


if __name__ == "__main__":
    unittest.main()
