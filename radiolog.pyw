#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lanzador de RadioLog.
  Windows: doble clic en este archivo (no abre consola).
  Linux:   python3 radiolog.pyw

El programa vive en la carpeta app/. Aquí solo quedan este lanzador, la base de datos
(radiolog.db) y la carpeta respaldos/.
"""
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

try:
    from app.radiolog import main
    main()
except Exception:
    # Un .pyw no tiene consola: si falla al iniciar, el error se muestra en una ventana.
    detalle = traceback.format_exc()
    try:
        (RAIZ / "radiolog_error.log").write_text(detalle, encoding="utf-8")
    except OSError:
        pass
    try:
        import tkinter
        from tkinter import messagebox
        raiz = tkinter.Tk()
        raiz.withdraw()
        messagebox.showerror("RadioLog no pudo iniciar",
                             detalle[-1500:] + "\n\n(El detalle quedó en radiolog_error.log)")
    except Exception:
        print(detalle, file=sys.stderr)
