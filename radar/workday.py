"""Coleta dos painéis públicos Workday de Natura e Santander."""

import json
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .career_portals import ler_portal
from .linkedin import pesquisar_brave
from .matching import aceita_senioridade
from .text import extrair_texto_html, normalizar_texto


PAINEIS_PILOTO = {
    "visa.wd5.myworkdayjobs.com": "Visa",
    "natura.wd501.myworkdayjobs.com": "NaturaCarreiras",
    "santander.wd3.myworkdayjobs.com": "SantanderCareers",
}
CAMINHO_VAGA = re.compile(r"/job/(?:[\w.%~-]+/)*[\w.%~-]+")
IDIOMA = re.compile(r"^/[a-z]{2}-[a-zA-Z]{2}(?=/)")


def identificar_workday(url):
    partes = urlsplit(url)
    painel = PAINEIS_PILOTO.get(partes.hostname)
    caminho = IDIOMA.sub("", partes.path).strip("/")
    if painel and caminho == painel:
        return "workday", partes.hostname
    return None


def ler_painel(host, caminho, corpo=None):
    painel = PAINEIS_PILOTO[host]
    empresa = host.split(".", 1)[0]
    endereco = f"https://{host}/wday/cxs/{empresa}/{painel}{caminho}"
    for tentativa in range(2):
        try:
            return json.loads(ler_portal(endereco, {"Accept": "application/json"}, corpo=corpo))
        except HTTPError as erro:
            erro.close()
            if tentativa or erro.code not in {429, 502, 503, 504}:
                raise
            espera = (erro.headers or {}).get("Retry-After", "3")
            if not espera.isdecimal() or int(espera) > 10:
                raise
            time.sleep(max(1, int(espera)))


def ler_vaga_workday(empresa, host, caminho):
    painel = PAINEIS_PILOTO[host]
    detalhes = ler_painel(host, caminho)["jobPostingInfo"]
    url = f"https://{host}/pt-BR/{painel}{caminho}"
    codigo = detalhes.get("jobReqId") or caminho
    locais = [detalhes.get("location"), *(detalhes.get("additionalLocations") or [])]
    return (
        url, f"workday:{host}:{codigo}", detalhes["title"], empresa,
        " · ".join(local for local in locais if local),
        detalhes.get("startDate"), extrair_texto_html(detalhes.get("jobDescription") or ""),
    )


class ListagemParcial(ValueError):
    """Motivo controlado para exibição no histórico."""


def coletar_workday(empresa, host, niveis):
    """Percorre a listagem pública e lê os anúncios com senioridade."""
    tamanho = 20
    vistos = set()
    painel_visa = host == "visa.wd5.myworkdayjobs.com"
    deslocamento = 0
    total = None
    expiradas = 0
    for _ in range(100):
        pagina = ler_painel(host, "/jobs", {
            "appliedFacets": {}, "limit": tamanho, "offset": deslocamento, "searchText": "Brazil" if painel_visa else "",
        })
        anuncios = pagina["jobPostings"]
        if not isinstance(anuncios, list):
            raise ValueError("Formato de página inválido")
        # Páginas seguintes podem trazer total zero, mesmo com anúncios.
        if total is None and pagina.get("total"):
            total = int(pagina["total"])
        if not anuncios:
            if total and deslocamento < total:
                raise ListagemParcial(f"Página vazia após {deslocamento} de {total} anúncios")
            break
        anteriores = len(vistos)
        for anuncio in anuncios:
            caminho = anuncio["externalPath"]
            if not CAMINHO_VAGA.fullmatch(caminho) or caminho in vistos:
                continue
            vistos.add(caminho)
            if aceita_senioridade(anuncio["title"], niveis):
                try:
                    yield ler_vaga_workday(empresa, host, caminho)
                except HTTPError as erro:
                    if erro.code not in {404, 410}:
                        raise
                    expiradas += 1
            else:
                url = f"https://{host}/pt-BR/{PAINEIS_PILOTO[host]}{caminho}"
                yield url, f"workday:{host}:{caminho}", anuncio["title"], empresa, "", None, ""
        if len(vistos) == anteriores:
            raise ListagemParcial(f"Página repetida ou inválida após {deslocamento} anúncios")
        deslocamento += len(anuncios)
        if total is not None and deslocamento >= total:
            break
    else:
        raise ListagemParcial(f"Limite de 100 páginas após {deslocamento} anúncios")
    if expiradas:
        raise ListagemParcial(f"{expiradas} anúncios indisponíveis (HTTP 404 ou 410)")


def coletar_workday_pela_brave(empresa, host, chave_api, niveis):
    """Localiza anúncios no índice da Brave e confirma os dados no Workday."""
    painel = PAINEIS_PILOTO[host]
    termos = dict.fromkeys(t.replace('"', '') for nivel in niveis for t in (nivel, normalizar_texto(nivel)))
    filtro = " OR ".join(f'"{t}"' for t in termos if t)
    consulta = f"site:{host}" + (f" ({filtro})" if filtro else "")
    resultados = pesquisar_brave(
        consulta, chave_api,
        count=10, operators_fallback="false",
    )
    vistos = set()
    prefixo = f"/{painel}/job/"
    for resultado in resultados:
        try:
            partes = urlsplit(resultado.get("url") or "")
        except ValueError:
            continue
        caminho_publico = IDIOMA.sub("", partes.path)
        if partes.scheme != "https" or partes.netloc != host or not caminho_publico.startswith(prefixo):
            continue
        caminho = caminho_publico.removeprefix(f"/{painel}")
        if not CAMINHO_VAGA.fullmatch(caminho) or caminho in vistos:
            continue
        vistos.add(caminho)
        try:
            yield ler_vaga_workday(empresa, host, caminho)
        except HTTPError as erro:
            if erro.code not in {404, 410}:
                raise
