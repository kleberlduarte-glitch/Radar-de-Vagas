import platform
import sys
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
SOURCE = Path(__file__).resolve().parent
RUNTIME = Path(sys.base_prefix)
sys.path.insert(0, str(ROOT))
from radar.config import APP_VERSION

PORTABLE = ROOT / f"Radar-de-Carreira-{APP_VERSION}-Orbita-Portatil-Windows-x64.zip"


def gerar_pacote_portatil():
    if sys.platform != "win32" or platform.machine().upper() != "AMD64" or sys.maxsize <= 2**32:
        raise SystemExit("Execute esta compilacao no Python x64 para Windows.")
    try:
        pdf = distribution("pypdf")
    except PackageNotFoundError:
        raise SystemExit("Instale pypdf neste Python para incluir a importacao de PDF no pacote.") from None
    with TemporaryDirectory(dir=ROOT) as directory:
        package = Path(directory) / "radar.zip"
        with ZipFile(package, "w", ZIP_DEFLATED, compresslevel=9) as bundle:
            for name in ("app.py", "layout.html", "criterios-padrao.json", "LEIA-ME.md", "LEIA-ME_MAPS.md"):
                bundle.write(ROOT / name, name)
            for path in (ROOT / "radar").glob("*.py"):
                bundle.write(path, f"radar/{path.name}")
            bundle.write(SOURCE / "iniciar_radar.py", "iniciar_radar.py")
            bundle.writestr("Abrir Radar.cmd", (
                '@echo off\r\n'
                'title Radar de Carreira\r\n'
                '"%~dp0Python\\python.exe" -E -s -B "%~dp0iniciar_radar.py"\r\n'
                'if errorlevel 1 pause\r\n'
            ))
            bundle.writestr("COMO-ABRIR.txt", (
                "Radar de Carreira para Windows x64\r\n\r\n"
                "1. Extraia todos os arquivos do ZIP para uma pasta.\r\n"
                "2. Na pasta extraida, execute Abrir Radar.cmd.\r\n"
                "3. O Radar abrira no navegador. Mantenha a janela do Radar aberta durante o uso.\r\n\r\n"
                "4. Abra Sobre no menu lateral para consultar o manual.\r\n"
                "O Python e o leitor de PDF ja estao incluidos. Os dados ficam em %LOCALAPPDATA%\\Radar de Carreira\\Dados.\r\n"
            ))

            for pattern in ("python.exe", "python[0-9]*.dll", "vcruntime*.dll", "LICENSE.txt"):
                for path in RUNTIME.glob(pattern):
                    if not path.stem.endswith("t"):
                        bundle.write(path, f"Python/{path.name}")
            for path in (RUNTIME / "DLLs").iterdir():
                if path.suffix in {".dll", ".pyd"}:
                    bundle.write(path, f"Python/DLLs/{path.name}")
            for path in (RUNTIME / "Lib").rglob("*.py"):
                relative = path.relative_to(RUNTIME)
                if relative.parts[1] not in {"site-packages", "ensurepip", "test", "idlelib", "turtledemo"}:
                    bundle.write(path, f"Python/{relative.as_posix()}")
            for relative in pdf.files or ():
                raiz = relative.parts[0]
                if "__pycache__" not in relative.parts and (raiz == "pypdf" or raiz.endswith(".dist-info")):
                    bundle.write(pdf.locate_file(relative), f"Python/Lib/site-packages/{relative.as_posix()}")
        package.replace(PORTABLE)
    print(PORTABLE)


if __name__ == "__main__":
    gerar_pacote_portatil()
