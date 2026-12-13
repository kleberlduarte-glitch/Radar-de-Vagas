import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .b3 import CAMINHO_LISTA_B3, SITE_B3, identificar_painel_b3
from .career_portals import BRADESCO_HOME, MASTERCARD_CARREIRAS, MELI, METLIFE_BRASIL, PICPAY_CARREIRAS, PORTAL_SOURCES
from .config import DB, LABELS, ROOT
from .database import ler_configuracao_do_banco
from .providers import interpretar_fontes
from .text import listar_linhas_unicas, normalizar_texto
from .workday import PAINEIS_PILOTO, identificar_workday


def caminho_criterios():
    """Localiza o JSON editável ao lado do banco de dados ativo."""
    return DB.with_name("criterios.json")


def criterios_padrao():
    """Carrega os critérios iniciais distribuídos com o aplicativo."""
    return json.loads((ROOT / "criterios-padrao.json").read_text(encoding="utf-8-sig"))


def ler_criterios():
    current = json.loads(caminho_criterios().read_text(encoding="utf-8-sig"))
    if not isinstance(current, dict):
        raise ValueError("Objeto JSON esperado.")
    return criterios_padrao() | current


def sites_de_carreira(value):
    """Valida cada empresa e seu endereço HTTPS, preservando a URL original."""
    sites = []
    for line in listar_linhas_unicas(value):
        company, separator, url = (part.strip() for part in line.partition("|"))
        parts = urlsplit(url)
        if not separator or not company or parts.scheme != "https" or not parts.hostname or parts.username is not None or any(char.isspace() for char in url):
            raise ValueError("Use um site de carreira por linha no formato Empresa | URL HTTPS.")
        sites.append((company, url))
    return sites


def identificar_painel(url):
    """Identifica o provedor e o código do painel a partir do link público."""
    partes = urlsplit(url)
    host = partes.hostname
    caminho = partes.path.strip("/").split("/")[0]
    if host == "nu.com" and partes.path.startswith("/pt/carreiras"):
        return "ashby", "nubank"
    if host == "jornada.stone.com.br" and caminho == "vagas-abertas":
        return "greenhouse", "stone"
    if host == "jobs.lever.co" and re.fullmatch(r"[a-zA-Z0-9_-]+", caminho):
        return "lever", caminho
    if host == "cielo.inhire.app" and caminho == "tecnologia":
        return "inhire", "cielo"
    if host in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
        if re.fullmatch(r"[a-zA-Z0-9_-]+", caminho):
            return "greenhouse", caminho
    if host == "jobs.ashbyhq.com" and re.fullmatch(r"[a-zA-Z0-9_-]+", caminho):
        return "ashby", caminho
    gupy = re.fullmatch(r"([a-z0-9-]+)\.gupy\.io", host or "")
    if gupy and gupy[1] not in {"www", "portal", "api"}:
        return "gupy", gupy[1]
    inhire = re.fullmatch(r"([a-z0-9-]+)\.inhire\.app", host or "")
    if inhire and caminho in {"", "vagas"} and inhire[1] not in {"www", "api", "auth", "files"}:
        return "inhire", inhire[1]
    return identificar_workday(url) or identificar_painel_b3(url)


def fontes_automaticas(criterios):
    """Reúne painéis cadastrados, fontes antigas e integrações do Radar."""
    fontes = interpretar_fontes(criterios.get("fontes", ""))
    fontes.extend(PORTAL_SOURCES)
    for empresa, url in sites_de_carreira(criterios.get("sites_carreira", "")):
        painel = identificar_painel(url)
        if painel:
            fontes.append((empresa, *painel))
    unicas = {}
    for empresa, provedor, painel in fontes:
        if provedor == "greenhouse" and painel.casefold() == "nubank":
            provedor = "ashby"
        unicas.setdefault((provedor, painel.casefold()), (empresa, provedor, painel))
    return list(unicas.values())


def site_integrado(empresa):
    """Indica se a fonte faz parte das integrações fornecidas com o Radar."""
    return any(normalizar_texto(empresa) == normalizar_texto(nome) for nome, _, _ in PORTAL_SOURCES)


def listar_sites_de_carreira(criterios):
    """Lista os atalhos e indica quais empresas entram na busca automática."""
    sites = sites_de_carreira(criterios.get("sites_carreira", ""))
    fontes = fontes_automaticas(criterios)
    empresas = {normalizar_texto(empresa).rstrip(".") for empresa, _, _ in fontes}
    paineis = {(provedor, painel.casefold()) for _, provedor, painel in fontes}
    resultado = []
    exibidas = set()
    for empresa, url in sites:
        nome = normalizar_texto(empresa)
        painel = identificar_painel(url)
        automatico = nome.rstrip(".") in empresas or (
            painel is not None and (painel[0], painel[1].casefold()) in paineis
        )
        resultado.append((empresa, url, automatico))
        exibidas.add(nome)
    for empresa, provedor, painel in fontes:
        nome = normalizar_texto(empresa)
        if nome in exibidas:
            continue
        url = {
            "lever": f"https://jobs.lever.co/{painel}",
            "greenhouse": f"https://job-boards.greenhouse.io/{painel}",
            "ashby": f"https://jobs.ashbyhq.com/{painel}",
            "gupy": f"https://{painel}.gupy.io/",
            "cornerstone": BRADESCO_HOME,
            "eightfold": MELI + "/careers",
            "oracle": PICPAY_CARREIRAS + "/jobs",
            "phenom": MASTERCARD_CARREIRAS + "/search-results?country=Brazil",
            "inhire": f"https://{painel}.inhire.app/vagas",
            "avature": METLIFE_BRASIL,
            "smartrecruiters": f"https://careers.smartrecruiters.com/{painel}",
            "workday": f"https://{painel}/pt-BR/{PAINEIS_PILOTO[painel]}" if provedor == "workday" else "",
            "b3": SITE_B3 + CAMINHO_LISTA_B3,
        }[provedor]
        resultado.append((empresa, url, True))
        exibidas.add(nome)
    return sorted(resultado, key=lambda site: normalizar_texto(site[0]))


def salvar_criterios(values):
    """Persiste os critérios em JSON por substituição atômica."""
    path = caminho_criterios()
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        json.dump(values, output, ensure_ascii=False, indent=2)
        output.write("\n")
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def carregar_configuracao():
    """Migra critérios antigos quando necessário e carrega os valores validados."""
    defaults = criterios_padrao()
    saved = ler_configuracao_do_banco()
    try:
        path = caminho_criterios()
        if not path.exists():
            migrated = defaults | {key: int(saved[key]) if key == "limite" else listar_linhas_unicas(saved[key])
                                   for key in defaults if key in saved}
            salvar_criterios(migrated)
        values = ler_criterios()
        if type(values["limite"]) is not int or not 0 <= values["limite"] <= 100:
            raise ValueError("Limite fora do intervalo de 0 a 100.")
        for key in LABELS:
            if key != "limite" and (not isinstance(values[key], list) or not all(isinstance(item, str) for item in values[key])):
                raise ValueError(f"{key} deve ser uma lista de textos.")
        interpretar_fontes("\n".join(values["fontes"]))
        sites_de_carreira("\n".join(values["sites_carreira"]))
    except (OSError, ValueError) as error:
        raise ValueError(f"Confira criterios.json. {error}") from error
    return {key: str(values[key]) if key == "limite" else "\n".join(values[key])
            for key in LABELS} | {"busca_executada": saved.get("busca_executada")}
