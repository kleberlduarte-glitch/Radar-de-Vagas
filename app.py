"""Ponto de entrada do Radar de Vagas."""

import argparse

from radar.config import APP_NAME
from radar.web import iniciar_servidor


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=f"Inicia o {APP_NAME}.")
    parser.add_argument("--abrir", action="store_true", help="Abre o Radar no navegador.")
    args = parser.parse_args()
    try:
        iniciar_servidor(open_browser=args.abrir)
    except KeyboardInterrupt:
        pass
