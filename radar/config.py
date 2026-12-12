import os
import secrets
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "Radar de Carreira"
APP_VERSION = "1.5.0"
DB = Path(os.environ.get("RADAR_DB", ROOT / "vagas.sqlite3"))
TOKEN = secrets.token_urlsafe(24)


def chave_busca_linkedin():
    return os.environ.get("BRAVE_SEARCH_API_KEY", "").strip()


PORT = int(os.environ.get("RADAR_PORT", "8765"))
ORIGIN = f"http://127.0.0.1:{PORT}"
SEARCH_PERIODS = {1: "Última 1 hora", 24: "Últimas 24 horas", 72: "Últimos 3 dias",
                  168: "Últimos 7 dias", 240: "Últimos 10 dias"}
LABELS = {
    "senioridade": "Senioridade no título (uma por linha, vazio aceita todas)",
    "empresas": "Empresas de interesse", "cargos": "Cargos e áreas-alvo",
    "palavras": "Palavras-chave complementares", "inclusao": "Termos PcD",
    "locais": "Localizações e modalidades", "competencias": "Competências profissionais",
    "complementares": "Formação e projetos próprios", "fontes": "Fontes oficiais de carreira",
    "gupy": "Palavras-chave na Gupy",
    "sites_carreira": "Links de carreira (Empresa | URL)",
    "limite": "Percentual mínimo para aderência",
}
CRITERIOS_EDITAVEIS = tuple(chave for chave in LABELS if chave not in {"fontes", "sites_carreira"})
