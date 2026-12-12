import json
from urllib.request import Request, urlopen

from .identity import padronizar_url
from .contexto import ConsultaPublica, Fonte
from .text import extrair_texto_html


def recuperar_contexto_brave(consulta: ConsultaPublica, chave: str) -> list[Fonte]:
    """Recupera fontes públicas usando somente cargo e empresa."""
    texto = " ".join(f'{consulta.title} {consulta.company}'.split()[:60])[:550]
    dados = json.dumps({"q": texto, "country": "BR", "search_lang": "pt-br",
                        "count": 8, "safesearch": "moderate"}).encode("utf-8")
    requisicao = Request(
        "https://api.search.brave.com/res/v1/llm/context", data=dados,
        headers={"Accept": "application/json", "Content-Type": "application/json",
                 "X-Subscription-Token": chave},
    )
    with urlopen(requisicao, timeout=20) as resposta:
        retorno = json.loads(resposta.read(1_000_000))
    fontes = retorno.get("grounding", {}).get("generic", [])
    if not isinstance(fontes, list):
        raise ValueError("Formato do contexto da Brave inesperado.")

    relacionados = []
    vistos = set()
    for fonte in fontes[:20]:
        if not isinstance(fonte, dict) or not isinstance(fonte.get("url"), str):
            continue
        try:
            url = fonte["url"]
            padronizar_url(url)
        except ValueError:
            continue
        if url in vistos or not isinstance(fonte.get("snippets"), list):
            continue
        vistos.add(url)
        trechos = [extrair_texto_html(trecho[:3000])[:650] for trecho in fonte["snippets"][:3]
                   if isinstance(trecho, str) and trecho.strip()]
        if not any(trechos):
            continue
        titulo = fonte.get("title")
        relacionados.append({
            "url": url,
            "titulo": extrair_texto_html(titulo[:200]) if isinstance(titulo, str) else url,
            "trechos": trechos,
            "mesma_vaga": False,
        })
    return relacionados
