"""Sugestões públicas para conferência. Nenhum link sugerido é aberto automaticamente."""
import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from http.client import HTTPSConnection
from urllib.parse import urljoin, urlsplit

from .text import extrair_texto_html


class Pagina(HTMLParser):
    def __init__(self, portal):
        super().__init__()
        self.portal = portal
        self.links = {}
        self.tag = self.href = ""
        self.texto = []

    def incluir(self, href, titulo, descricao=""):
        if not isinstance(href, str) or not isinstance(titulo, str) or not titulo.strip():
            return
        try:
            url = urljoin(self.portal, href).split("#")[0]
            destino = urlsplit(url)
            if (destino.scheme != "https" or destino.netloc != urlsplit(self.portal).netloc
                    or "\\" in url or len(url) > 2000 or len(self.links) >= 40):
                return
        except ValueError:
            return
        if descricao or url not in self.links:
            self.links[url] = (titulo.strip()[:250], descricao[:1500])

    def estruturado(self, obj, nivel=0):
        if nivel > 10:
            return
        if isinstance(obj, list):
            for item in obj:
                self.estruturado(item, nivel + 1)
        elif isinstance(obj, dict):
            if obj.get("@type") == "JobPosting":
                descricao = extrair_texto_html(str(obj.get("description") or ""))
                self.incluir(obj.get("url") or self.portal, obj.get("title"), descricao)
            for key in ("@graph", "itemListElement", "item", "mainEntity"):
                self.estruturado(obj.get(key), nivel + 1)

    def handle_starttag(self, tag, attrs):
        atributos = dict(attrs)
        if tag == "a" or (tag == "script" and atributos.get("type") == "application/ld+json"):
            self.tag, self.texto = tag, []
            self.href = atributos.get("href") or ""

    def handle_data(self, data):
        if self.tag:
            self.texto.append(data)

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        self.tag = ""
        if tag == "script":
            try:
                self.estruturado(json.loads("".join(self.texto)))
            except (ValueError, RecursionError):
                pass
        elif self.href and re.search(r"(?:job|vaga|position|oportunidade|career|requisicao)s?[/=-].+", self.href, re.I):
            self.incluir(self.href, " ".join(" ".join(self.texto).split()))


def coletar_pagina(empresa, portal):
    """Uma leitura HTTPS, sem redirecionamentos, mantendo o host TLS e o IP público validado."""
    origem = urlsplit(portal)
    if origem.scheme != "https" or not origem.hostname or origem.username is not None or origem.port not in (443, None):
        raise ValueError("O portal precisa de HTTPS público.")
    enderecos = socket.getaddrinfo(origem.hostname, 443, socket.AF_INET, socket.SOCK_STREAM)
    ip = enderecos[0][4][0]
    if not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast:
        raise ValueError("Endereço não público.")
    conexao = HTTPSConnection(origem.hostname, timeout=8)
    conexao._create_connection = lambda *args, **kwargs: socket.create_connection((ip, 443), timeout=8)
    try:
        conexao.request("GET", (origem.path or "/") + ("?" + origem.query if origem.query else ""),
                        headers={"Accept": "text/html", "User-Agent": "Radar-de-Carreira/1.5"})
        resposta = conexao.getresponse()
        if resposta.status != 200:
            raise ValueError(f"HTTP {resposta.status} na página cadastrada.")
        parser = Pagina(portal)
        parser.feed(resposta.read(1_500_000).decode("utf-8", "replace"))
        parser.close()
    finally:
        conexao.close()
    for url, (titulo, trecho) in parser.links.items():
        yield url, "", titulo, empresa, "", None, trecho
