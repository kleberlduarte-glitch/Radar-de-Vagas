import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .database import salvar_link_linkedin_encontrado
from .identity import validar_url_vaga_linkedin
from .text import normalizar_texto, extrair_texto_html


def extrair_palavras_titulo(value):
    """Normaliza pontuação, marcação e a abreviação de senioridade."""
    words = re.findall(r"\w+", normalizar_texto(extrair_texto_html(value)))
    return " ".join("senior" if word == "sr" else word for word in words)


def titulo_corresponde(title, company, location):
    role = extrair_palavras_titulo(title)
    employer = extrair_palavras_titulo(company)
    if not role or not employer:
        return None
    role, employer = re.escape(role), re.escape(employer)
    place = extrair_palavras_titulo(location)
    city = extrair_palavras_titulo(location.split(",", 1)[0])
    suffix = r"(?: (?:em|in) .+)?"
    if city:
        city_suffix = rf"{re.escape(city)}(?: [a-z]{{2}})?(?: bra[sz]il)?"
        suffix = rf"(?: (?:em|in) .+| (?:{re.escape(place)}|{city_suffix}))?"
    return re.compile(
        rf"(?:{role} (?:at |na empresa |na |no |em )?{employer}"
        rf"|(?:a empresa )?{employer} (?:hiring|esta contratando(?: para o cargo de)?) {role})"
        rf"{suffix}(?: linkedin(?: jobs)?)?"
    )


def encontrar_vaga_linkedin(title, company, location, api_key):
    """Procura anúncios indexados e aceita somente uma correspondência de título e empresa."""
    heading = titulo_corresponde(title, company, location)
    if heading is None:
        return None, "mismatch"
    query = f"site:linkedin.com/jobs/view {title} {company}"
    results = pesquisar_brave(query, api_key)

    matches = set()
    has_job_results = False
    for result in results:
        try:
            url = validar_url_vaga_linkedin(result.get("url", ""))
        except ValueError:
            continue
        has_job_results = True
        if heading.fullmatch(extrair_palavras_titulo(result.get("title", ""))):
            matches.add(url)
    if len(matches) == 1:
        return matches.pop(), "matched"
    if matches:
        return None, "ambiguous"
    return None, "mismatch" if has_job_results else "no_jobs"


def pesquisar_brave(consulta, chave_api, **opcoes):
    """Retorna os resultados da busca Web da Brave."""
    parametros = urlencode({
        "q": consulta[:350], "count": 20, "country": "BR", "search_lang": "pt-br",
        "safesearch": "moderate", **opcoes,
    })
    requisicao = Request(
        f"https://api.search.brave.com/res/v1/web/search?{parametros}",
        headers={"Accept": "application/json", "X-Subscription-Token": chave_api},
    )
    with urlopen(requisicao, timeout=10) as resposta:
        return json.loads(resposta.read(2_000_001)).get("web", {}).get("results", [])


def vincular_vaga_linkedin(job, api_key):
    if job["linkedin_url"] or re.match(r"https://(?:[a-z0-9-]+\.)?linkedin\.com/jobs/view/", job["url"]):
        return "already_linked"
    url, status = encontrar_vaga_linkedin(job["title"], job["company"], job["location"], api_key)
    if url:
        return "linked" if salvar_link_linkedin_encontrado(job["id"], url) else "already_linked"
    return status
