"""Coletor da lista pública de carreiras da B3."""

import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

from .career_portals import ler_portal
from .identity import identificar_vaga_b3
from .matching import aceita_senioridade
from .text import extrair_texto_html, listar_linhas_unicas, normalizar_texto


SITE_B3 = "https://vagas.b3.com.br"
CAMINHO_LISTA_B3 = "/go/todas-vagas/4559419/"


def identificar_painel_b3(url):
    partes = urlsplit(url)
    if partes.hostname == "vagas.b3.com.br" and partes.path.rstrip("/") + "/" == CAMINHO_LISTA_B3:
        return "b3", "4559419"
    return None


class DetalhesB3(HTMLParser):
    """Lê apenas o cargo, a localização e a descrição no HTML do anúncio."""

    def __init__(self, pagina):
        super().__init__()
        self.campos = {}
        self.campo = self.tag = None
        self.nivel = 0
        self.feed(pagina)
        self.close()

    def handle_starttag(self, tag, atributos):
        if self.campo:
            if tag == self.tag:
                self.nivel += 1
            if tag in {"br", "p", "div", "li", "ul", "h2", "h3"}:
                self.campos[self.campo].append("\n")
            return
        atributos = dict(atributos)
        if atributos.get("id") == "job-title" and tag == "h1":
            self.campo = "cargo"
        elif atributos.get("id") == "job-location" and tag == "p":
            self.campo = "local"
        elif atributos.get("itemprop") == "description" and tag == "span":
            self.campo = "descricao"
        if self.campo:
            self.campos[self.campo] = []
            self.tag = tag
            self.nivel = 1

    def handle_endtag(self, tag):
        if self.campo and tag == self.tag:
            self.nivel -= 1
            if self.nivel == 0:
                self.campo = self.tag = None

    def handle_data(self, dados):
        if self.campo:
            self.campos[self.campo].append(dados)

    def texto(self, campo):
        return "\n".join(listar_linhas_unicas("".join(self.campos.get(campo, []))))


def ler_anuncio_b3(url):
    detalhes = DetalhesB3(ler_portal(url))
    cargo = detalhes.texto("cargo")
    local = " ".join(detalhes.texto("local").split())
    descricao = detalhes.texto("descricao")
    if not (cargo and local and descricao):
        raise ValueError("Detalhes da vaga da B3 indisponíveis.")
    trecho = re.search(r"\bdata da publicacao\s*:\s*(\d{2}/\d{2}/\d{4})\b", normalizar_texto(descricao))
    data = None
    if trecho:
        try:
            data = datetime.strptime(trecho[1], "%d/%m/%Y").date().isoformat()
        except ValueError:
            pass
    return cargo, local, data, descricao


def coletar_b3(empresa, niveis):
    """Percorre a listagem pública e lê a data na descrição das vagas sênior."""
    pagina = ler_portal(SITE_B3 + CAMINHO_LISTA_B3)
    total = re.search(r'jobRecordsFound:\s*parseInt\("(\d+)"\)', pagina)
    tamanho = re.search(r'jobRecordsPerPage:\s*parseInt\("([1-9]\d*)"\)', pagina)
    if not (total and tamanho):
        raise ValueError("Total de vagas da B3 indisponível.")
    total, tamanho = int(total[1]), int(tamanho[1])
    ids_vistos = set()
    falha_detalhe = None
    for deslocamento in range(0, min(total, 200), tamanho):
        if deslocamento:
            pagina = ler_portal(
                f"{SITE_B3}/tile-search-results/category/4559419/?startrow={deslocamento}"
            )
        novos = 0
        for caminho, titulo in re.findall(r'<a\b[^>]*\bhref="(/job/[^"]+)"[^>]*>(.*?)</a>', pagina, re.S):
            url = SITE_B3 + caminho
            codigo = identificar_vaga_b3(url)
            if not codigo or codigo in ids_vistos:
                continue
            ids_vistos.add(codigo)
            novos += 1
            cargo = extrair_texto_html(titulo)
            local, data, descricao = "", None, ""
            if aceita_senioridade(cargo, niveis):
                try:
                    cargo, local, data, descricao = ler_anuncio_b3(url)
                except (OSError, ValueError) as erro:
                    falha_detalhe = falha_detalhe or erro
                    continue
            yield url, f"b3:{codigo}", cargo, empresa, local, data, descricao
        if novos != min(tamanho, total - deslocamento):
            raise ValueError("Paginação da B3 incompleta.")
    if len(ids_vistos) != total:
        raise ValueError("Limite de páginas da B3 atingido.")
    if falha_detalhe:
        raise falha_detalhe
