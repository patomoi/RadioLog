#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas de los horarios de swskeds (RadioLog 1.4). Se corren junto con las demás:
    py -m unittest discover -s tests -v
"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app import herramientas as h      # noqa: E402
from app import nucleo as n            # noqa: E402

CABECERA = "Frequency,M,Station,On,Off,Language,Site,TX_Country,Days,Target,Notes,Pwr,Azi,Org_Country,Source,Date"

SWSKEDS = CABECERA + """
198000,AM,BBC R4,500,100,English,Droitwich,UK,.mtwtf.,,BBC R4,250,,,Aoki,
171000,AM,"Radio Mediterranee Intl,",500,2400,French/Arabic/,Nador,Morocco,smtwtfs,,MEDI1,1600,ND,,Aoki,
20500,CW,RJH66 Bishkek,441,447,Time Signal,Bishkek Beta,Kyrgyzstan,smtwtfs,CAs,bk,,,Kyrgyzstan,EiBi,
6150000,AM,Radio Prueba,1000,959,Spanish,Santiago,Chile,s......,SAm,,100,ND,,HFCC,
malo,AM,X,0,2400,?,S,UK,smtwtfs,,,,,,Aoki,
"""

EIBI = ("kHz:75;Time(UTC):93;Days:59;ITU:49;Station:201;Lng:49;Target:62;Remarks:135;P:35;Start:60;Stop:60;\n"
        "6150;0000-0100;;CHL;Radio Test;S;SAm;;;;\n"
        "9600;2300-0100;Mo-Fr;D;DW;G;Eu;;;;\n")


def escribir(carpeta, nombre, texto, codificacion="utf-8"):
    ruta = Path(carpeta) / nombre
    ruta.write_text(texto, encoding=codificacion, newline="")
    return ruta


class PruebasLectores(unittest.TestCase):

    def test_dias(self):
        esperado = {"smtwtfs": "", ".mtwtf.": "Mo-Fr", "s......": "Su", "......s": "Sa",
                    "s.....s": "Sa,Su", ".m.w.f.": "Mo,We,Fr", "sm.wtfs": "Mo,We-Su", "xyz": "", "": ""}
        for entrada, salida in esperado.items():
            with self.subTest(entrada):
                self.assertEqual(h.dias_swskeds(entrada), salida)

    def test_dias_se_entienden_en_la_busqueda(self):
        self.assertEqual(h.dias_activos(h.dias_swskeds(".mtwtf.")), {0, 1, 2, 3, 4})
        self.assertEqual(h.dias_activos(h.dias_swskeds("s.....s")), {5, 6})
        self.assertIsNone(h.dias_activos(h.dias_swskeds("smtwtfs")))

    def test_horas_sin_ceros(self):
        self.assertEqual(h._minutos_swskeds("441"), 4 * 60 + 41)
        self.assertEqual(h._minutos_swskeds("0"), 0)
        self.assertEqual(h._minutos_swskeds("959"), 9 * 60 + 59)
        self.assertEqual(h._minutos_swskeds("2400"), 1440)
        for malo in ("", "abc", "2460", "2401", "17300"):
            with self.subTest(malo):
                with self.assertRaises(ValueError):
                    h._minutos_swskeds(malo)

    def test_reconoce_el_formato(self):
        self.assertTrue(h._es_swskeds(SWSKEDS))
        self.assertTrue(h._es_swskeds("\ufeff" + SWSKEDS))
        self.assertFalse(h._es_swskeds(EIBI))
        self.assertFalse(h._es_swskeds("a,b,c\n1,2,3\n"))


class PruebasTraducciones(unittest.TestCase):

    def test_paises(self):
        self.assertEqual(h.pais_itu("CHL"), "Chile")          # código de EiBi, como antes
        self.assertEqual(h.pais_itu("Russ.Fed."), "Rusia")
        self.assertEqual(h.pais_itu("UK"), "Reino Unido")
        self.assertEqual(h.pais_itu("Côte d'Ivoire"), "Costa de Marfil")
        self.assertEqual(h.pais_itu("HKG"), "Hong Kong")
        self.assertEqual(h.pais_itu("ZZZ"), "ZZZ")              # desconocido: igual

    def test_idiomas(self):
        self.assertEqual(h.idioma_eibi("S"), "Español")         # código de EiBi, como antes
        self.assertEqual(h.idioma_eibi("English"), "Inglés")
        self.assertEqual(h.idioma_eibi("French/Arabic/"), "Francés/Árabe/")
        self.assertEqual(h.idioma_eibi("F,E"), "Francés,Inglés")
        self.assertEqual(h.idioma_eibi("Time Signal"), "Señal horaria")
        self.assertEqual(h.idioma_eibi("Multilingual"), "Multilingüe")
        for igual in ("?", "CW", "TB", "Papasena", ""):
            with self.subTest(igual):
                self.assertEqual(h.idioma_eibi(igual), igual)


class PruebasImportacion(unittest.TestCase):

    def setUp(self):
        self.db = n.BaseDatos(":memory:")
        self.con = self.db.con
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def importar_swskeds(self, **kw):
        ruta = escribir(self.dir.name, "s.csv", SWSKEDS, **kw)
        return h.importar_horarios(self.con, ruta)

    def test_importa_y_convierte(self):
        self.assertEqual(self.importar_swskeds(), (4, 1))        # la fila con frecuencia «malo» se descarta
        r = h.buscar_horarios(self.con, 198, 0.5)[0]
        self.assertEqual((r["khz"], r["inicio"], r["fin"], r["dias"]), (198.0, 300, 60, "Mo-Fr"))
        self.assertEqual((r["fuente"], r["sitio"], r["potencia"], r["modo"]), ("Aoki", "Droitwich", "250", "AM"))
        self.assertEqual(h.buscar_horarios(self.con, 6150, 0.5)[0]["khz"], 6150.0)    # llegó en Hz
        self.assertIn("swskeds", h.resumen_horarios(self.con)[1])

    def test_campo_con_coma_entre_comillas(self):
        self.importar_swskeds()
        r = h.buscar_horarios(self.con, 171, 0.5)[0]
        self.assertEqual(r["estacion"], "Radio Mediterranee Intl,")
        self.assertEqual(r["fin"], 1440)

    def test_busca_en_espanol_y_en_ingles(self):
        self.importar_swskeds()
        for texto, cantidad in (("reino unido", 1), ("united", 0), ("uk", 1), ("marruecos", 1),
                                ("francés", 1), ("french", 1), ("droitwich", 1), ("señal horaria", 1)):
            with self.subTest(texto):
                self.assertEqual(len(h.buscar_horarios(self.con, texto=texto)), cantidad)

    def test_dias_y_medianoche(self):
        self.importar_swskeds()
        # BBC R4: 05:00-01:00 de lunes a viernes (cruza la medianoche)
        self.assertEqual(len(h.buscar_horarios(self.con, 198, 0.5, minuto=30, dia=1)), 1)    # martes 00:30
        self.assertEqual(len(h.buscar_horarios(self.con, 198, 0.5, minuto=30, dia=0)), 0)    # lunes 00:30 (empezó el domingo)
        self.assertEqual(len(h.buscar_horarios(self.con, 198, 0.5, minuto=600, dia=5)), 0)   # sábado
        # Radio Prueba: solo domingos, 10:00 a 09:59 (casi todo el día)
        self.assertEqual(len(h.buscar_horarios(self.con, 6150, 0.5, minuto=720, dia=6)), 1)
        self.assertEqual(len(h.buscar_horarios(self.con, 6150, 0.5, minuto=720, dia=2)), 0)

    def test_filtro_por_fuente(self):
        self.importar_swskeds()
        self.assertEqual(len(h.buscar_horarios(self.con)), 4)
        self.assertEqual(len(h.buscar_horarios(self.con, fuente="Aoki")), 2)
        self.assertEqual(len(h.buscar_horarios(self.con, fuente="HFCC")), 1)
        self.assertEqual(len(h.buscar_horarios(self.con, fuente="Otra")), 0)

    def test_archivo_con_bom_o_en_latin1(self):
        self.assertEqual(self.importar_swskeds(codificacion="utf-8-sig"), (4, 1))
        texto = CABECERA + "\n5000000,AM,Radio X,0,2400,French,Abidjan,Côte d'Ivoire,smtwtfs,,,,,,HFCC,\n"
        ruta = escribir(self.dir.name, "l.csv", texto, "latin-1")
        self.assertEqual(h.importar_horarios(self.con, ruta), (1, 0))
        r = h.buscar_horarios(self.con, 5000, 0.5)[0]
        self.assertEqual(h.pais_itu(r["itu"]), "Costa de Marfil")

    def test_eibi_sigue_funcionando_y_reemplaza(self):
        self.importar_swskeds()
        ruta = escribir(self.dir.name, "e.csv", EIBI, "latin-1")
        self.assertEqual(h.importar_horarios(self.con, ruta), (2, 0))
        self.assertEqual(h.resumen_horarios(self.con)[0], 2)             # reemplazó al de swskeds
        self.assertEqual({r["fuente"] for r in h.buscar_horarios(self.con)}, {"EiBi"})
        self.assertEqual(len(h.buscar_horarios(self.con, texto="chile")), 1)
        self.assertEqual(len(h.buscar_horarios(self.con, 9600, 0.5, minuto=23 * 60 + 30, dia=0)), 1)

    def test_importar_eibi_es_el_mismo_importador(self):
        ruta = escribir(self.dir.name, "e.csv", EIBI)
        self.assertEqual(h.importar_eibi(self.con, ruta), (2, 0))

    def test_archivo_ajeno(self):
        ruta = escribir(self.dir.name, "x.csv", "a,b,c\n1,2,3\n")
        with self.assertRaises(ValueError):
            h.importar_horarios(self.con, ruta)


class PruebasMigracion(unittest.TestCase):

    def test_base_antigua_gana_las_columnas_nuevas(self):
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "vieja.db"
            con = sqlite3.connect(ruta)
            con.execute("CREATE TABLE horarios (id INTEGER PRIMARY KEY AUTOINCREMENT, khz REAL NOT NULL, "
                        "inicio INTEGER NOT NULL, fin INTEGER NOT NULL, dias TEXT, itu TEXT, estacion TEXT, "
                        "idioma TEXT, objetivo TEXT, notas TEXT, persist TEXT, desde TEXT, hasta TEXT)")
            con.execute("INSERT INTO horarios (khz, inicio, fin, dias, itu, estacion, idioma, objetivo, notas) "
                        "VALUES (6150, 0, 60, '', 'CHL', 'Radio Vieja', 'S', '', '')")
            con.commit()
            con.close()
            db = n.BaseDatos(ruta)
            try:
                columnas = {r[1] for r in db.con.execute("PRAGMA table_info(horarios)")}
                self.assertTrue({"modo", "sitio", "potencia", "azimut", "fuente", "buscar"} <= columnas)
                # la fila vieja no tiene texto preparado: la búsqueda lo calcula al vuelo
                self.assertEqual(len(h.buscar_horarios(db.con, texto="chile")), 1)
                self.assertEqual(len(h.buscar_horarios(db.con, texto="español")), 1)
            finally:
                db.cerrar()


if __name__ == "__main__":
    unittest.main()
