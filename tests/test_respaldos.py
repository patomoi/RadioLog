#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de RadioLog 1.5: versión de la estructura de la base y respaldo automático.
    py -m unittest discover -s tests -v
"""
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import nucleo as n            # noqa: E402


def escucha(db):
    return db.insertar("escuchas", dict(fecha_utc="2026-01-01", hora_utc="10:00", banda="SW",
                                        frecuencia_khz=6150.0, estacion="Radio X", pais="Chile"))


class PruebasVersionDeEstructura(unittest.TestCase):

    def test_base_nueva_guarda_la_version(self):
        db = n.BaseDatos(":memory:")
        self.assertEqual(db.con.execute("PRAGMA user_version").fetchone()[0], n.VERSION_ESQUEMA)

    def test_no_abre_una_base_de_version_mas_nueva(self):
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "futura.db"
            con = sqlite3.connect(ruta)
            con.execute(f"PRAGMA user_version = {n.VERSION_ESQUEMA + 1}")
            con.execute("CREATE TABLE algo (x)")
            con.commit()
            con.close()
            with self.assertRaises(RuntimeError) as e:
                n.BaseDatos(ruta)
            self.assertIn("más nueva", str(e.exception))

    def test_base_sin_version_se_abre_y_queda_versionada(self):
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "vieja.db"
            sqlite3.connect(ruta).close()                       # user_version = 0
            db = n.BaseDatos(ruta)
            try:
                self.assertEqual(db.con.execute("PRAGMA user_version").fetchone()[0], n.VERSION_ESQUEMA)
            finally:
                db.cerrar()


class PruebasRespaldoAutomatico(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = n.BaseDatos(Path(self.dir.name) / "prueba.db")
        self.addCleanup(self.db.cerrar)
        self.carpeta = Path(self.dir.name) / "respaldos"

    def autos(self):
        return sorted(self.carpeta.glob("radiolog_auto_*.db")) if self.carpeta.exists() else []

    def test_base_vacia_no_se_respalda(self):
        self.assertIsNone(self.db.respaldar_auto())
        self.assertEqual(self.autos(), [])

    def test_en_memoria_no_se_respalda(self):
        db = n.BaseDatos(":memory:")
        escucha(db)
        self.assertIsNone(db.respaldar_auto())

    def test_crea_y_no_repite_dentro_de_la_semana(self):
        escucha(self.db)
        ruta = self.db.respaldar_auto()
        self.assertTrue(Path(ruta).exists())
        self.assertEqual(len(self.autos()), 1)
        self.assertIsNone(self.db.respaldar_auto())              # ya hay uno reciente
        copia = sqlite3.connect(ruta)
        try:
            self.assertEqual(copia.execute("SELECT COUNT(*) FROM escuchas").fetchone()[0], 1)
        finally:
            copia.close()

    def test_rotacion_conserva_los_ultimos_y_no_toca_los_manuales(self):
        escucha(self.db)
        self.carpeta.mkdir()
        hace_un_mes = time.time() - 30 * 86400
        for i in range(1, 6):
            vieja = self.carpeta / f"radiolog_auto_2020010{i}_000000.db"
            vieja.write_bytes(b"x")
            os.utime(vieja, (hace_un_mes, hace_un_mes))
        manual = self.carpeta / "radiolog_respaldo_20200101_000000.db"
        manual.write_bytes(b"x")
        nueva = self.db.respaldar_auto(cada_dias=7, conservar=3)
        nombres = [p.name for p in self.autos()]
        self.assertEqual(len(nombres), 3)
        self.assertIn(Path(nueva).name, nombres)
        self.assertNotIn("radiolog_auto_20200101_000000.db", nombres)      # la más antigua se fue
        self.assertIn("radiolog_auto_20200105_000000.db", nombres)
        self.assertTrue(manual.exists())

    def test_respaldo_manual_sigue_igual(self):
        escucha(self.db)
        ruta = self.db.respaldar()
        self.assertTrue(Path(ruta).name.startswith("radiolog_respaldo_"))


if __name__ == "__main__":
    unittest.main()
