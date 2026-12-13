import json
from datetime import datetime, timezone
import re
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from .identity import padronizar_url, converter_data_para_utc
from .text import listar_linhas_unicas, extrair_texto_html


def interpretar_fontes(value):
    """Valida e interpreta as linhas de configuração de Greenhouse e Ashby."""
    result = []
    for line in listar_linhas_unicas(value):
        fields = [part.strip() for part in line.split("|")]
        if len(fields) != 3 or not fields[0] or fields[1] not in {"greenhouse", "ashby", "gupy"} or not re.fullmatch(r"[a-zA-Z0-9_-]+", fields[2]):
            raise ValueError("Use o formato Empresa | greenhouse, ashby ou gupy | identificador.")
        result.append(fields)
    return result


def coletar_fonte_oficial(source):
    """Consulta um painel oficial e converte os resultados para o formato interno."""
    company, provider, board = source
    endpoint = {
        "greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
        "lever": f"https://api.lever.co/v0/postings/{board}?mode=json",
        "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{board}",
    }[provider]
    request = Request(endpoint, headers={"User-Agent": "Radar-de-Vagas/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=12) as response:
        data = json.loads(response.read(16_000_001))
    if provider == "lever":
        for item in data:
            local = item["categories"].get("location") or ""
            if item.get("workplaceType") == "remote":
                local += " Remoto"
            data_ms = item.get("createdAt")
            publicada = datetime.fromtimestamp(data_ms / 1000, timezone.utc).isoformat() if data_ms else None
            partes = [item.get("descriptionPlain", "")]
            partes.extend(extrair_texto_html(bloco["content"]) for bloco in item.get("lists", []))
            partes.append(item.get("additionalPlain", ""))
            yield (padronizar_url(item["hostedUrl"]), f"lever:{board}:{item['id']}", item["text"],
                   company, local.strip(), publicada, "\n".join(filter(None, partes)))
        return
    for item in data["jobs"]:
        if provider == "greenhouse":
            location = (item.get("location") or {}).get("name", "")
            url = item.get("absolute_url", "")
            raw_date = item.get("first_published")
            description = extrair_texto_html(item.get("content") or "")
            external_id = str(item["id"])
        else:
            if item.get("isListed") is False:
                continue
            location = ", ".join(filter(None, [item.get("location"), item.get("workplaceType")]))
            url = item.get("jobUrl", "")
            raw_date = item.get("publishedAt")
            description = item.get("descriptionPlain") or extrair_texto_html(item.get("descriptionHtml") or "")
            external_id = item.get("id") or url
        if not url or not item.get("title"):
            continue
        yield (padronizar_url(url), f"{provider}:{board}:{external_id}", item["title"], company,
               location, raw_date, description)


def coletar_gupy(term, cutoff, board=None):
    """Percorre os resultados públicos da Gupy para um termo de busca."""
    for page in range(1, 10):
        url = "https://portal.gupy.io/job-search/term=" + quote(term, safe="")
        if page > 1:
            url += f"&page={page}"
        request = Request(url, headers={"User-Agent": "Radar-de-Vagas/1.1", "Accept": "text/html"})
        with urlopen(request, timeout=12) as response:
            markup = response.read(8_000_001).decode("utf-8")
        match = re.search(r'<script\s+id="__NEXT_DATA__"[^>]*>(.*?)</script>', markup, re.S)
        if not match:
            raise ValueError("Formato da página Gupy desconhecido.")
        listing = json.loads(match[1])["props"]["pageProps"]["initialJobList"]
        items = listing["data"]
        if not items:
            return
        dates = []
        for item in items:
            published = item.get("publishedDate")
            try:
                dates.append(converter_data_para_utc(published) if published else None)
            except ValueError:
                dates.append(None)
            if not item.get("jobUrl") or not item.get("name") or not item.get("id"):
                continue
            if board and urlsplit(item["jobUrl"]).hostname != f"{board}.gupy.io":
                continue
            location = ", ".join(filter(None, [item.get("city"), item.get("state")]))
            if item.get("workplaceType") == "remote":
                location = location + " · Remoto" if location else "Remoto"
            description = extrair_texto_html(item.get("description") or "")
            description = re.sub(r"(?i)(requisitos e qualificações|responsabilidades e atribuições|informações adicionais)", r"\n\1\n", description)
            if item.get("disabilities") or (item.get("badges") or {}).get("isPWD"):
                description += "\nVaga sinalizada para PcD pela Gupy."
            yield (padronizar_url(item["jobUrl"]), f"gupy:{item['id']}", item["name"],
                   term if board else item.get("careerPageName") or "Confidencial", location, published, description)
        pagination = listing["pagination"]
        if pagination["offset"] + pagination["limit"] >= pagination["total"]:
            return
        if all(dates) and dates == sorted(dates, reverse=True) and dates[-1] < cutoff:
            return
