import os
import runpy
import sys
from pathlib import Path

data = Path(os.environ["LOCALAPPDATA"]) / "Radar de Carreira" / "Dados"
data.mkdir(parents=True, exist_ok=True)
os.environ["RADAR_DB"] = str(data / "vagas.sqlite3")
sys.argv.append("--abrir")
runpy.run_module("app", run_name="__main__")
