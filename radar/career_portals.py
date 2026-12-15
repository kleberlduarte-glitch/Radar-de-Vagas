"""Coletores complementares de portais públicos de carreira."""

import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from .linkedin import pesquisar_brave

from .identity import padronizar_url, converter_data_para_utc
from .matching import aceita_senioridade
from .text import normalizar_texto, extrair_texto_html

MELI = "https://mercadolibre.eightfold.ai"
BRADESCO = "https://bradesco.csod.com"
BRADESCO_HOME = BRADESCO + "/ux/ats/careersite/1/home/?c=bradesco"
BRAZIL_TIME = timezone(timedelta(hours=-3))
PICPAY_HOST = "https://epdm.fa.la1.oraclecloud.com"
PICPAY_CARREIRAS = PICPAY_HOST + "/hcmUI/CandidateExperience/pt-BR/sites/PicPay"
PICPAY_API = PICPAY_HOST + "/hcmRestApi/resources/latest/"
MASTERCARD_CARREIRAS = "https://careers.mastercard.com/us/en"
METLIFE_CARREIRAS = "https://www.metlifecareers.com/pt_BR/ml"
METLIFE_BRASIL = METLIFE_CARREIRAS + "/SearchJobs?12310=116505&listFilterMode=1"
INHIRE_API = "https://api.inhire.app/job-posts/public/pages"
PORTAL_SOURCES = (("Bradesco", "cornerstone", "bradesco"),
                  ("Mercado Livre", "eightfold", "Brazil"),
                  ("Mercado Livre", "eightfold", "Sudeste,Brazil"),
                  ("BTG Pactual", "greenhouse", "btgpactual"),
                  ("Serasa Experian", "smartrecruiters", "Experian"),
                  ("PicPay", "oracle", "PicPay"),
                  ("Mastercard", "phenom", "mastercard"),
                  ("MetLife", "avature", "metlife-br"),
                  ("Alelo Brasil", "inhire", "alelo"),
                  ("Banco Pine", "inhire", "bancopine"),
                  ("Livelo Brasil", "inhire", "livelo"))


def localizacao_no_sudeste(localizacao):
    """Reconhece a localização regional genérica usada pelo Mercado Livre."""
    return bool(re.fullmatch(r"sudeste\s*,\s*(?:brasil|brazil)", normalizar_texto(localizacao).strip()))


def ler_portal(url, cabecalhos=None, corpo=None, usar_tls_windows=False):
    """Lê uma página pública com prazo e tamanho máximos."""
    cabecalhos = {"User-Agent": "Mozilla/5.0", **(cabecalhos or {})}
    dados = json.dumps(corpo).encode() if corpo is not None else None
    if dados is not None:
        cabecalhos["Content-Type"] = "application/json"
    if usar_tls_windows and sys.platform == "win32":
        # curl usa a validação de certificados do Windows, inclusive o repositório corporativo.
        configuracao = [f"header = {json.dumps(f'{chave}: {valor}')}" for chave, valor in cabecalhos.items()]
        if dados is not None:
            configuracao.append(f"data = {json.dumps(dados.decode())}")
        resultado = subprocess.run(
            ["curl.exe", "--fail", "--silent", "--show-error", "--max-time", "12",
             "--max-filesize", "4000000", "--config", "-", url],
            input="\n".join(configuracao).encode(), capture_output=True, timeout=14,
        )
        if resultado.returncode:
            trecho = re.search(rb"returned error: (\d+)", resultado.stderr)
            codigo = f"HTTP {trecho[1].decode()}" if trecho else f"curl {resultado.returncode}"
            raise OSError(codigo)
        return resultado.stdout.decode("utf-8")
    with urlopen(Request(url, data=dados, headers=cabecalhos), timeout=12) as resposta:
        conteudo = resposta.read(4_000_001)
    if len(conteudo) > 4_000_000:
        raise ValueError("Resposta do portal acima do limite.")
    return conteudo.decode("utf-8")


def localizacao_mercado_livre(locais, descricao):
    """Detalha a localização regional quando o anúncio declara o local de trabalho."""
    local_listado = ", ".join(locais)
    if not localizacao_no_sudeste(local_listado):
        return local_listado
    for linha in descricao.splitlines():
        texto = normalizar_texto(linha).strip(" *#–—\t-")
        trecho = re.match(
            r"^(?:local(?:izacao)? (?:de|do) trabalho\s*:\s*|"
            r"(?:trabalho|atuacao) (?:presencial|hibrid[ao])\s+em\s+)(.+)",
            texto,
        )
        if trecho:
            return linha.strip(" *#–—\t-")
    return local_listado


def ler_descricao_mercado_livre(url, cabecalhos):
    """Extrai a descrição dos dados estruturados na página da vaga."""
    pagina = ler_portal(url, cabecalhos)
    blocos = re.findall(
        r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        pagina, re.S | re.I,
    )
    for bloco in blocos:
        detalhes = json.loads(bloco)
        if isinstance(detalhes, dict) and detalhes.get("@type") == "JobPosting":
            descricao = extrair_texto_html(detalhes["description"])
            if descricao:
                return descricao
            break
    raise ValueError("Descrição pública do Mercado Livre indisponível.")


def coletar_mercado_livre(inicio, agora, local_pesquisado, niveis):
    """Consulta a localização solicitada e obtém a descrição das vagas candidatas."""
    cabecalhos = {"Referer": MELI + "/careers"}
    deslocamento = 0
    ids_vistos = set()
    for _ in range(50):
        consulta = urlencode(dict(domain="mercadolibre.com", start=deslocamento, location=local_pesquisado))
        dados = json.loads(ler_portal(MELI + "/api/pcsx/search?" + consulta, cabecalhos))["data"]
        anuncios = dados["positions"]
        if not anuncios and deslocamento < dados["count"]:
            raise ValueError("Paginação do Mercado Livre incompleta.")
        for anuncio in anuncios:
            id_vaga = str(anuncio["id"])
            if not id_vaga.isascii() or not id_vaga.isdecimal() or id_vaga in ids_vistos:
                raise ValueError("Identificador repetido ou inválido no Mercado Livre.")
            ids_vistos.add(id_vaga)
            cargo = anuncio["name"]
            locais = anuncio.get("locations") or []
            data_original = anuncio.get("postedTs")
            publicacao = datetime.fromtimestamp(int(data_original), timezone.utc) if data_original else None
            url = f"{MELI}/careers/job/{id_vaga}"
            descricao = ""
            if publicacao and inicio <= publicacao <= agora and aceita_senioridade(cargo, niveis):
                descricao = ler_descricao_mercado_livre(url, cabecalhos)
            yield (url, f"eightfold:mercadolibre:{id_vaga}", cargo, "Mercado Livre",
                   localizacao_mercado_livre(locais, descricao),
                   publicacao.isoformat() if publicacao else None, descricao)
        deslocamento += len(anuncios)
        if deslocamento >= dados["count"]:
            return
    raise ValueError("Limite de páginas do Mercado Livre atingido.")


def coletar_caixa_vida(empresa, niveis):
    origem = "https://caixavidaeprevidencia.gupy.io"
    pagina = ler_portal(origem + "/")
    dados = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', pagina, re.S)
    if not dados:
        raise ValueError("Formato Gupy desconhecido")
    for item in json.loads(dados[1])["props"]["pageProps"]["jobs"]:
        codigo = int(item["id"])
        url = f"{origem}/jobs/{codigo}"
        posto = item["workplace"]
        endereco = posto.get("address") or {}
        local = ", ".join(filter(None, [endereco.get("city"), endereco.get("stateShortName")]))
        if posto.get("workplaceType") == "remote":
            local += " Remoto"
        data, descricao = None, ""
        if aceita_senioridade(item["title"], niveis):
            pagina = ler_portal(url)
            for bloco in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', pagina, re.S):
                vaga = json.loads(bloco)
                if isinstance(vaga, dict) and vaga.get("@type") == "JobPosting":
                    data = vaga.get("datePosted")
                    descricao = extrair_texto_html(vaga.get("description") or "")
                    break
        yield url, f"gupy:{codigo}", item["title"], empresa, local, data, descricao


def buscar_links_portal(empresa, portal, chave):
    """Retorna sugestões do índice público apenas para conferência."""
    origem = urlsplit(portal)
    consulta = f'site:{origem.hostname} "{empresa}" (vaga OR job OR oportunidade) Brasil'
    vistos = set()
    for resultado in pesquisar_brave(consulta, chave, operators_fallback="false"):
        url = resultado.get("url") or ""
        titulo = extrair_texto_html(resultado.get("title") or "")
        try:
            link = urlsplit(url)
        except ValueError:
            continue
        if (link.scheme != "https" or link.hostname != origem.hostname or link.username is not None
                or not titulo or not link.path.strip("/") or url.rstrip("/") == portal.rstrip("/")
                or url in vistos):
            continue
        vistos.add(url)
        yield url, "", titulo, empresa, "", None, extrair_texto_html(resultado.get("description") or "")[:1500]


def coletar_bradesco():
    """Usa a sessão anônima do portal para ler anúncios e datas de publicação."""
    pagina_inicial = ler_portal(BRADESCO_HOME, usar_tls_windows=True)
    contexto = re.search(r'csod\.context\s*=\s*(\{[^\n]+?\});', pagina_inicial)
    if not contexto:
        raise ValueError("Sessão pública do Bradesco indisponível.")
    sessao = json.loads(contexto[1])
    cabecalhos = {"Authorization": "Bearer " + sessao["token"], "Origin": BRADESCO,
               "CSOD-Accept-Language": sessao["cultureName"]}
    tamanho = 50
    ids_vistos = set()
    for pagina in range(1, 21):
        corpo = dict(careerSiteId=1, careerSitePageId=1, pageNumber=pagina, pageSize=tamanho,
                       cultureId=sessao["cultureID"], cultureName=sessao["cultureName"],
                       searchText="", states=[], countryCodes=[], cities=[], placeID="", radius=0,
                       postingsWithinDays=None, customFieldCheckboxKeys=[],
                       customFieldDropdowns=[], customFieldRadios=[])
        dados = json.loads(ler_portal("https://us.api.csod.com/rec-job-search/external/jobs",
                                      cabecalhos, corpo, usar_tls_windows=True))["data"]
        anuncios = dados["requisitions"]
        if not anuncios and len(ids_vistos) < dados["totalCount"]:
            raise ValueError("Paginação do Bradesco incompleta.")
        for anuncio in anuncios:
            id_vaga = str(anuncio["requisitionId"])
            if not id_vaga.isascii() or not id_vaga.isdecimal() or id_vaga in ids_vistos:
                raise ValueError("Identificador repetido ou inválido no Bradesco.")
            ids_vistos.add(id_vaga)
            data_texto = anuncio.get("postingEffectiveDate")
            publicacao = None
            if data_texto:
                try:
                    publicacao = datetime.strptime(data_texto, "%d/%m/%Y").date().isoformat()
                except ValueError:
                    pass
            locais = [", ".join(local[chave] for chave in ("city", "state", "country") if local.get(chave))
                         for local in anuncio.get("locations") or []]
            url = f"{BRADESCO}/ux/ats/careersite/1/home/requisition/{id_vaga}?c=bradesco"
            yield (url, f"cornerstone:bradesco:{id_vaga}", anuncio["displayJobTitle"], "Bradesco",
                   " · ".join(locais), publicacao, extrair_texto_html(anuncio.get("externalDescription") or ""))
        if len(ids_vistos) >= dados["totalCount"]:
            return
    raise ValueError("Limite de páginas do Bradesco atingido.")


def coletar_picpay(niveis):
    """Lê o painel público e a descrição das vagas sênior no Oracle Recruiting."""
    tamanho = 25
    ids_vistos = set()
    for deslocamento in range(0, 500, tamanho):
        query = urlencode({"onlyData": "true", "expand": "requisitionList",
                           "finder": f"findReqs;siteNumber=PicPay,limit={tamanho},offset={deslocamento}"})
        pagina = json.loads(ler_portal(PICPAY_API + "recruitingCEJobRequisitions?" + query))["items"][0]
        anuncios = pagina["requisitionList"] or []
        for item in anuncios:
            codigo = str(item["Id"])
            if not re.fullmatch(r"[0-9]+", codigo) or codigo in ids_vistos:
                raise ValueError("Identificador repetido ou inválido no PicPay.")
            ids_vistos.add(codigo)
            cargo = item["Title"]
            local = item.get("PrimaryLocation") or ""
            data = item.get("PostedDate")
            descricao = ""
            if aceita_senioridade(cargo, niveis):
                query = urlencode({"onlyData": "true", "finder": f"ById;Id={codigo},siteNumber=PicPay"})
                resultados = json.loads(ler_portal(PICPAY_API + "recruitingCEJobRequisitionDetails?" + query))["items"]
                detalhe = next((vaga for vaga in resultados if str(vaga["Id"]) == codigo), None)
                if not detalhe:
                    raise ValueError("Detalhes da vaga do PicPay indisponíveis.")
                local = ", ".join(filter(None, [detalhe.get("PrimaryLocation") or local, detalhe.get("WorkplaceType")]))
                data = detalhe.get("ExternalPostedStartDate") or data
                descricao = extrair_texto_html(detalhe.get("ExternalDescriptionStr") or "")
                for secao, campo in (("Responsabilidades", "ExternalResponsibilitiesStr"),
                                     ("Requisitos", "ExternalQualificationsStr")):
                    texto = extrair_texto_html(detalhe.get(campo) or "")
                    if texto:
                        descricao += f"\n{secao}\n{texto}"
            yield (f"{PICPAY_CARREIRAS}/job/{codigo}", f"oracle:picpay:{codigo}", cargo,
                   "PicPay", local, data, descricao)
        if len(ids_vistos) >= pagina["TotalJobsCount"]:
            return
        if not anuncios:
            raise ValueError("Paginação do PicPay incompleta.")
    raise ValueError("Limite de páginas do PicPay atingido.")


def coletar_mastercard(inicio, agora, niveis):
    """Lê a contagem e os anúncios do Brasil na listagem pública da Mastercard."""
    ids_vistos = set()
    for deslocamento in range(0, 200, 10):
        consulta = urlencode({"country": "Brazil", "from": deslocamento, "s": 1})
        pagina = ler_portal(f"{MASTERCARD_CARREIRAS}/search-results?{consulta}")
        _, marca, script = pagina.partition("phApp.ddo = ")
        if not marca:
            raise ValueError("Listagem da Mastercard indisponível.")
        dados = json.JSONDecoder().raw_decode(script.lstrip())[0]["eagerLoadRefineSearch"]["data"]
        paises = next((facet["value"] for facet in dados["aggregations"] if facet["field"] == "country"), None)
        if paises is None:
            raise ValueError("Contagem por país indisponível na Mastercard.")
        total = paises.get("Brazil", 0)
        if not total:
            return
        novos = 0
        for item in dados["jobs"]:
            if item.get("country") != "Brazil":
                continue
            codigo, slug, cargo = item["jobId"], item["jobSeqNo"], item["title"]
            if not re.fullmatch(r"R-[0-9]+", codigo) or not re.fullmatch(r"[A-Za-z0-9]+", slug):
                raise ValueError("Identificador de vaga inválido na Mastercard.")
            if codigo in ids_vistos:
                continue
            ids_vistos.add(codigo)
            novos += 1
            local = item.get("cityStateCountry") or item.get("location") or ""
            data = item.get("postedDate")
            data = data[:10] if data else None
            url = f"{MASTERCARD_CARREIRAS}/job/{slug}"
            descricao = ""
            if (data and inicio.astimezone(BRAZIL_TIME).date().isoformat() <= data <= agora.astimezone(BRAZIL_TIME).date().isoformat()
                    and aceita_senioridade(cargo, niveis)):
                detalhe = ler_portal(url)
                for script in re.findall(r'<script[^>]*type=["\x27]application/ld\+json["\x27][^>]*>(.*?)</script>',
                                         detalhe, re.S):
                    schema = json.loads(script)
                    if isinstance(schema, dict) and schema.get("@type") == "JobPosting":
                        descricao = extrair_texto_html(schema.get("description") or "")
                        break
                if not descricao:
                    raise ValueError("Descrição da vaga da Mastercard indisponível.")
            yield url, f"phenom:mastercard:{codigo}", cargo, "Mastercard", local, data, descricao
        if len(ids_vistos) >= total:
            return
        if not novos:
            raise ValueError("Paginação das vagas brasileiras da Mastercard incompleta.")
    raise ValueError("Limite de páginas da Mastercard atingido.")


def coletar_inhire(empresa, painel, niveis):
    """Lê as vagas públicas e a primeira publicação no painel da Inhire."""
    origem = f"https://{painel}.inhire.app"
    headers = {"X-Tenant": painel, "Origin": origem, "Referer": origem + "/"}
    pagina = json.loads(ler_portal(INHIRE_API, headers))
    vistos = set()
    for anuncio in pagina["jobsPage"] or []:
        if anuncio.get("status") != "published":
            continue
        codigo = anuncio["jobId"]
        if not re.fullmatch(r"[a-f0-9-]{36}", codigo):
            raise ValueError("Identificador inválido na Inhire.")
        if codigo in vistos:
            continue
        vistos.add(codigo)
        cargo = anuncio["displayName"].strip()
        local = anuncio.get("location") or ""
        modalidade = anuncio.get("workplaceType")
        data = None
        descricao = ""
        if aceita_senioridade(cargo, niveis):
            detalhes = json.loads(ler_portal(f"{INHIRE_API}/{codigo}", headers))
            if detalhes.get("jobId") != codigo:
                raise ValueError("O portal retornou outro anúncio da Inhire.")
            if detalhes.get("status") != "published":
                continue
            data = detalhes.get("publishedAt")
            descricao = extrair_texto_html(detalhes.get("description") or "")
            local = detalhes.get("location") or local
            modalidade = detalhes.get("workplaceType") or modalidade
        if modalidade == "Remote":
            local = f"{local} · Remoto" if local else "Remoto"
        yield f"{origem}/vagas/{codigo}", f"inhire:{painel}:{codigo}", cargo, empresa, local, data, descricao


def coletar_metlife(niveis):
    """Lê os anúncios do filtro Brasil no portal oficial da MetLife."""
    tamanho = 6
    vistos = set()
    for deslocamento in range(0, 120, tamanho):
        consulta = urlencode({"12310": "[116505]", "12310_format": 9873, "listFilterMode": 1,
                              "jobRecordsPerPage": tamanho, "jobOffset": deslocamento})
        pagina = ler_portal(f"{METLIFE_CARREIRAS}/SearchJobs/?{consulta}")
        if not re.search(r'<option value="116505" selected="1">Brasil</option>', pagina):
            raise ValueError("Filtro Brasil indisponível na MetLife.")
        artigos = re.findall(r'<article class="article article--result"[^>]*>(.*?)</article>', pagina, re.S)
        for artigo in artigos:
            link = re.search(r'href="(' + re.escape(METLIFE_CARREIRAS)
                             + r'/JobDetail/[^"/]+/([0-9]+))"[^>]*>(.*?)</a>', artigo, re.S)
            if not link or link[2] in vistos:
                raise ValueError("Anúncio repetido ou inválido na MetLife.")
            url, codigo, titulo = link.groups()
            vistos.add(codigo)
            cargo = extrair_texto_html(titulo)
            local = re.search(r'<span class="list-item-location">(.*?)</span>', artigo, re.S)
            localizacao = extrair_texto_html(local[1]) if local else ""
            data = None
            descricao = ""
            if aceita_senioridade(cargo, niveis):
                detalhe = ler_portal(url)
                schema = re.search(r'<script type="application/ld\+json">(\{[^<]+\})</script>', detalhe)
                if schema:
                    data = json.loads(schema[1]).get("datePosted")
                for secao in re.findall(r'<article class="article article--details[^"]*"[^>]*>(.*?)</article>', detalhe, re.S):
                    texto = extrair_texto_html(secao)
                    cabecalho, _, corpo = texto.partition("\n")
                    if normalizar_texto(cabecalho) == "descricao e requisitos":
                        descricao = corpo
                        break
                if not descricao:
                    raise ValueError("Descrição da vaga da MetLife indisponível.")
            yield url, f"avature:metlife-br:{codigo}", cargo, "MetLife", localizacao, data, descricao
        if not re.search(rf"\bjobOffset={deslocamento + tamanho}(?:\D|$)", pagina):
            return
        if not artigos:
            raise ValueError("Paginação da MetLife incompleta.")
    raise ValueError("Limite de páginas da MetLife atingido.")


def coletar_smartrecruiters(empresa, painel, inicio, agora, niveis):
    """Consulta anúncios brasileiros e detalha as vagas sênior dentro do período."""
    endereco = f"https://api.smartrecruiters.com/v1/companies/{painel}/postings"
    deslocamento = 0
    ids_vistos = set()
    for _ in range(30):
        consulta = urlencode(dict(country="br", limit=100, offset=deslocamento))
        pagina = json.loads(ler_portal(endereco + "?" + consulta))
        anuncios = pagina["content"]
        for anuncio in anuncios:
            id_anuncio = anuncio["id"]
            if not id_anuncio or id_anuncio in ids_vistos:
                raise ValueError("Identificador repetido ou inválido no SmartRecruiters.")
            ids_vistos.add(id_anuncio)
            cargo = anuncio["name"]
            local = anuncio.get("location") or {}
            if local.get("country", "").lower() != "br":
                continue
            localizacao = local.get("fullLocation") or ", ".join(
                local[chave] for chave in ("city", "region") if local.get(chave)
            )
            if local.get("remote"):
                localizacao += " · Remoto" if localizacao else "Remoto"
            data_original = anuncio.get("releasedDate")
            try:
                publicacao = converter_data_para_utc(data_original) if data_original else None
            except ValueError:
                publicacao = None
            url = f"https://jobs.smartrecruiters.com/{painel}/{quote(id_anuncio, safe='')}"
            descricao = ""
            if publicacao and inicio <= publicacao <= agora and aceita_senioridade(cargo, niveis):
                detalhe = json.loads(ler_portal(endereco + "/" + quote(id_anuncio, safe="")))
                url = padronizar_url(detalhe.get("postingUrl") or url)
                secoes = detalhe["jobAd"]["sections"]
                descricao = "\n".join(
                    rotulo + extrair_texto_html(secoes[chave]["text"])
                    for chave, rotulo in (("jobDescription", ""), ("qualifications", "Qualificações\n"),
                                       ("additionalInformation", "Informações adicionais\n"))
                    if secoes.get(chave, {}).get("text")
                )
            yield (url, f"smartrecruiters:{painel}:{id_anuncio}", cargo, empresa, localizacao,
                   data_original, descricao)
        deslocamento += len(anuncios)
        if deslocamento >= pagina["totalFound"]:
            return
        if not anuncios:
            raise ValueError("Paginação do SmartRecruiters incompleta.")
    raise ValueError("Limite de páginas do SmartRecruiters atingido.")
