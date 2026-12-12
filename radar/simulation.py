"""Avaliação local de um anúncio sem gravar vagas ou alterar parâmetros."""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from .b3 import ler_anuncio_b3
from .career_portals import coletar_bradesco
from .config import CRITERIOS_EDITAVEIS, SEARCH_PERIODS
from .database import listar_vagas
from .discovery import filtrar_vaga
from .identity import chaves_identificacao_vaga, identificar_vaga_b3, padronizar_url
from .matching import calcular_aderencia
from .profile import comparar_perfil
from .providers import coletar_fonte_oficial
from .workday import CAMINHO_VAGA, IDIOMA, PAINEIS_PILOTO, ler_vaga_workday


def consultar_link(link):
    url = padronizar_url(link)
    chaves = chaves_identificacao_vaga(url)
    for job in listar_vagas():
        if (chaves & chaves_identificacao_vaga(job["url"], job["source_id"])
                or chaves & chaves_identificacao_vaga(job["linkedin_url"])):
            return (job["title"], job["location"] or "", job["published"], job["description"],
                    (job["source_id"] or "").partition(":")[0], "Cópia salva no Radar")
    partes = urlsplit(url)
    host, path = partes.netloc, partes.path
    if host == "bradesco.csod.com" and re.fullmatch(r"/ux/ats/careersite/1/home/requisition/[0-9]+", path):
        codigo = path.rsplit("/", 1)[1]
        for vaga in coletar_bradesco():
            if vaga[1] == "cornerstone:bradesco:" + codigo:
                return (vaga[2], *vaga[4:], "cornerstone", "Portal do Bradesco")
    elif host == "vagas.b3.com.br" and identificar_vaga_b3(url):
        return (*ler_anuncio_b3("https://vagas.b3.com.br" + path), "b3", "Portal da B3")
    elif host in PAINEIS_PILOTO:
        prefixo = "/" + PAINEIS_PILOTO[host]
        caminho = IDIOMA.sub("", path)
        if caminho.startswith(prefixo + "/job/") and CAMINHO_VAGA.fullmatch(caminho[len(prefixo):]):
            vaga = ler_vaga_workday("", host, caminho[len(prefixo):])
            return (vaga[2], *vaga[4:], "workday", "Workday")
    elif host in {"boards.greenhouse.io", "job-boards.greenhouse.io", "jobs.ashbyhq.com"}:
        match = re.fullmatch(r"/([\w-]+)/(?:jobs/)?([\w-]+)", path, re.ASCII)
        if match:
            provedor = "ashby" if host == "jobs.ashbyhq.com" else "greenhouse"
            for vaga in coletar_fonte_oficial(("", provedor, match[1])):
                if vaga[1].split(":")[-1] == match[2]:
                    return (vaga[2], *vaga[4:], provedor, host)
    raise ValueError("Não encontrei o anúncio nas vagas salvas ou nos portais compatíveis. Preencha os dados manualmente.")


def simular(fields, cfg, perfil, agora=None):
    horas = int(fields["horas"])
    if horas not in SEARCH_PERIODS:
        raise ValueError("Escolha um período disponível.")
    criterios = cfg | {k: fields[k].strip() for k in CRITERIOS_EDITAVEIS if k in fields}
    if not criterios["limite"].isdecimal() or not 0 <= int(criterios["limite"]) <= 100:
        raise ValueError("A nota mínima precisa estar entre 0 e 100.")
    if fields.get("modo") == "manual":
        cargo, local, data, descricao = (fields.get(k, "").strip() for k in ("cargo", "local", "data", "descricao"))
        if not cargo or not descricao:
            raise ValueError("Informe o título e a descrição para simular.")
        provedor, origem = "manual", "Dados informados"
    else:
        if not fields.get("url", "").strip():
            raise ValueError("Cole o link de uma vaga ou use a opção manual.")
        cargo, local, data, descricao, provedor, origem = consultar_link(fields["url"])
    agora = agora or datetime.now(timezone.utc)
    detalhes, etapas = [], []
    motivo, _ = filtrar_vaga(cargo, local, data, descricao, provedor, criterios,
                             agora - timedelta(hours=horas), agora, detalhes, etapas)
    if motivo:
        estado = "Ficaria de fora"
    else:
        nota = calcular_aderencia(descricao, criterios)[0]
        etapas[-1] += f" · {nota}%"
        lacuna = comparar_perfil(cargo, descricao, perfil["atividades"])[0] if perfil else ""
        estado = "Para revisão manual" if lacuna else "Aderente"
        if lacuna:
            detalhes.append(lacuna)
        elif perfil:
            etapas.append("Atividades em comum com o currículo")
        else:
            etapas.append("Sem currículo ativo")
    return dict(estado=estado, cargo=cargo, origem=origem, local=local, data=data,
                etapas=etapas, detalhes=detalhes, horas=horas)

