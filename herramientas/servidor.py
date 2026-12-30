"""Servidor para programar: lo reinicia cada vez que se guarda un archivo de backend/.

Se usa en vez de `uvicorn --reload` porque ese espera a que se cierren las conexiones, y la
agenda en vivo (SSE) nunca se cierra sola: con Turnos abierto se quedaba colgado al guardar.
"""
import subprocess
import sys
from pathlib import Path

from watchfiles import DefaultFilter, watch

BACKEND = Path(__file__).resolve().parents[1] / "backend"
ORDEN = [sys.executable, "-m", "uvicorn", "main:app", "--port", "8010"]


class SoloCodigo(DefaultFilter):
    """Los .py del backend, sin el entorno virtual ni las pruebas."""

    def __call__(self, cambio, ruta):
        partes = Path(ruta).relative_to(BACKEND).parts
        return ruta.endswith(".py") and partes[0] not in ("venv", "tests") and super().__call__(cambio, ruta)


def main():
    proceso = subprocess.Popen(ORDEN, cwd=BACKEND)
    try:
        for cambios in watch(BACKEND, watch_filter=SoloCodigo(), raise_interrupt=False):
            nombres = ", ".join(sorted({Path(ruta).name for _, ruta in cambios}))
            print(f"\n>>> Cambió {nombres}: reiniciando el servidor...", flush=True)
            proceso.kill()
            proceso.wait()
            proceso = subprocess.Popen(ORDEN, cwd=BACKEND)
    finally:
        proceso.kill()


if __name__ == "__main__":
    main()
