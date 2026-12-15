import re
import subprocess
from http.client import HTTPException
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError

from .b3 import coletar_b3
from .career_portals import (
    buscar_links_portal, coletar_caixa_vida, BRAZIL_TIME, coletar_bradesco, coletar_inhire, coletar_mastercard, coletar_mercado_livre,
    coletar_metlife, coletar_picpay,
    coletar_smartrecruiters, localizacao_no_sudeste,
)
from .criteria import fontes_automaticas, listar_sites_de_carreira
from .config import chave_busca_linkedin
from .database import conectar_banco, buscar_vaga_por_id, inserir_vaga, salvar_relatorio_busca, chaves_vagas_salvas
from .identity import converter_data_para_utc, chaves_identificacao_vaga
from .linkedin import vincular_vaga_linkedin
from .matching import aceita_senioridade, listar_pendencias_aderencia, calcular_aderencia
from .profile import comparar_perfil
from .providers import coletar_fonte_oficial, coletar_gupy
from .recovery import coletar_pagina
from . import nvidia
from .database import LIMITE_IA
from .text import contem_termo, listar_linhas_unicas, normalizar_texto
from .workday import ListagemParcial, coletar_workday, coletar_workday_pela_brave


def filtrar_vaga(cargo, localizacao, data, descricao, provedor, criterios, inicio, agora, detalhes=None, etapas=None):
    """Aplica os mesmos filtros a vagas coletadas e salvas."""
    if etapas is None:
        etapas = []
    if detalhes is None:
        detalhes = []
    if not aceita_senioridade(cargo, listar_linhas_unicas(criterios["senioridade"])):
        detalhes.append("Senioridade ausente ou diferente das configuradas.")
        return "title", None
    etapas.append("Senioridade")
    if not (any(contem_termo(cargo, termo) for termo in listar_linhas_unicas(criterios["cargos"])) or
            any(contem_termo(cargo + "\n" + descricao, termo)
                for termo in listar_linhas_unicas(criterios["palavras"]))):
        detalhes.append("Cargo e palavras-chave sem correspondência.")
        return "title", None
    etapas.append("Cargo ou palavra-chave")
    excecao_regional = provedor == "eightfold" and localizacao_no_sudeste(localizacao)
    if criterios["locais"].strip() and not excecao_regional and not any(
        contem_termo(localizacao, termo) for termo in listar_linhas_unicas(criterios["locais"])
    ):
        detalhes.append("Localização fora das opções configuradas.")
        return "location", None
    etapas.append("Localização")
    try:
        if not data:
            detalhes.append("Data de publicação ausente ou inválida.")
            return "undated", None
        if provedor in {"manual", "gupy", "cornerstone", "workday", "brave", "b3", "oracle", "phenom", "avature"} and re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
            publicacao = date.fromisoformat(data)
            dentro_do_periodo = inicio.astimezone(BRAZIL_TIME).date() <= publicacao <= agora.astimezone(BRAZIL_TIME).date()
        else:
            publicacao = converter_data_para_utc(data)
            dentro_do_periodo = inicio <= publicacao <= agora
    except ValueError:
        detalhes.append("Data de publicação ausente ou inválida.")
        return "undated", None
    if not dentro_do_periodo:
        detalhes.append("Publicação fora do período selecionado.")
        return "period", publicacao
    etapas.append("Período de publicação")
    nota, competencias, _ = calcular_aderencia(descricao, criterios)
    pendencias = listar_pendencias_aderencia(nota, competencias, criterios)
    if pendencias:
        if nota is not None:
            detalhes.append(f"Aderência de {nota}%.")
        detalhes.extend(pendencias)
        return "rating", publicacao
    etapas.append("Aderência")
    return "", publicacao


def diagnosticar(erro):
    """Expõe apenas mensagens controladas, sem URLs, credenciais ou respostas."""
    if isinstance(erro, ListagemParcial):
        return str(erro)
    if isinstance(erro, HTTPError):
        dica = {429: "limite de requisições, tente mais tarde", 403: "acesso recusado",
                404: "confira o painel", 401: "verifique a credencial"}.get(erro.code, "falha no portal")
        return f"HTTP {erro.code} · {dica}"
    if isinstance(getattr(erro, "reason", erro), (TimeoutError, subprocess.TimeoutExpired)):
        return "Tempo esgotado · tente novamente"
    if isinstance(erro, (HTTPException, OSError)):
        return "Falha de conexão · confira a rede e o portal"
    return f"Resposta inesperada do portal ({type(erro).__name__})"


def avaliar_sugestoes(sugestoes, criterios, autorizacao):
    """Compara anúncios novos com o perfil revisado, sem manter a transação aberta."""
    candidatos = []
    with closing(conectar_banco()) as db:
        conhecidas = chaves_vagas_salvas(db)
    for item in sugestoes:
        if item.get("triagem") != "anuncio" or not item["trecho"].strip():
            continue
        if not conhecidas.isdisjoint(chaves_identificacao_vaga(item["url"])):
            continue
        nota = calcular_aderencia(item["trecho"], criterios)[0]
        if nota is not None:
            candidatos.append((item, nota))
    for inicio in range(0, len(candidatos), nvidia.MAX_VAGAS):
        lote = candidatos[inicio:inicio + nvidia.MAX_VAGAS]
        textos = {str(i): item["cargo"] + "\n" + item["trecho"] for i, (item, _) in enumerate(lote, 1)}
        try:
            respostas = nvidia.executar(autorizacao, textos)
        except ValueError as erro:
            return str(erro)
        for i, (item, nota) in enumerate(lote, 1):
            ia, _ = respostas[str(i)]
            if ia is not None:
                item.update(radar=nota, ia=ia, media=(nota + ia) / 2)
    return ""


def buscar_vagas(criterios, agora=None, horas=24, perfil=None, *, usar_brave=False, recuperar="", autorizacao=None):
    """Orquestra a coleta, aplica os critérios e salva as vagas elegíveis."""
    agora = agora or datetime.now(timezone.utc)
    novas, duplicadas, sem_data, abaixo_do_minimo, para_revisao, erros = 0, 0, 0, 0, 0, []
    fontes_configuradas = fontes_automaticas(criterios)
    niveis = listar_linhas_unicas(criterios["senioridade"])
    termos_gupy = listar_linhas_unicas(criterios["gupy"])
    consultas = [(fonte[0], fonte) for fonte in fontes_configuradas]
    consultas += [(f"Gupy ({termo})", termo) for termo in termos_gupy]
    chave_api = chave_busca_linkedin() if usar_brave else ""
    if usar_brave and not chave_api:
        erros.append("Brave sem chave. Busca limitada às fontes diretas.")
    recuperar = recuperar if recuperar in ("publico", "ia") else ""
    if chave_api and not recuperar:
        consultas += [
            (f"{empresa} (Brave)", (empresa, "brave", painel))
            for empresa, provedor, painel in fontes_configuradas if provedor == "workday"
        ]
    sites = listar_sites_de_carreira(criterios)
    manuais = [(empresa, url) for empresa, url, automatico in sites
               if not automatico]
    if recuperar:
        consultas.extend((f"{empresa} (página pública)", (empresa, "pagina", url))
                         for empresa, url in manuais)
    empresas_manuais = [empresa for empresa, _ in manuais]
    if chave_api:
        consultas.extend((f"{empresa} (Brave)", (empresa, "brave-web", url))
                         for empresa, url in manuais)
    relatorio = {
        "sources": [],
        "brave": bool(chave_api),
        "manual": empresas_manuais,
        "mode": "Busca com perfil" if perfil is not None else "Busca unificada",
        "added_job_ids": [],
        "review_links": [],
        "sugestoes": [],
        "decisions": [],
    }

    inicio = agora - timedelta(hours=horas)

    def coletar_fonte(consulta):
        """Consulta uma fonte e retém os resultados obtidos antes de uma falha."""
        _, fonte = consulta
        iniciado = perf_counter()
        vagas = []
        falha = ""
        try:
            if isinstance(fonte, str):
                resultados = coletar_gupy(fonte, inicio)
            elif fonte[1] == "brave-web":
                resultados = buscar_links_portal(fonte[0], fonte[2], chave_api)
            elif fonte[1] == "pagina":
                resultados = coletar_pagina(fonte[0], fonte[2])
            elif fonte[1:] == ("gupy", "caixavidaeprevidencia"):
                resultados = coletar_caixa_vida(fonte[0], niveis)
            elif fonte[1] == "gupy":
                resultados = coletar_gupy(fonte[0], inicio, fonte[2])
            elif fonte[1] == "cornerstone":
                resultados = coletar_bradesco()
            elif fonte[1] == "eightfold":
                resultados = coletar_mercado_livre(inicio, agora, fonte[2], niveis)
            elif fonte[1] == "oracle":
                resultados = coletar_picpay(niveis)
            elif fonte[1] == "phenom":
                resultados = coletar_mastercard(inicio, agora, niveis)
            elif fonte[1] == "inhire":
                resultados = coletar_inhire(fonte[0], fonte[2], niveis)
            elif fonte[1] == "avature":
                resultados = coletar_metlife(niveis)
            elif fonte[1] == "smartrecruiters":
                resultados = coletar_smartrecruiters(fonte[0], fonte[2], inicio, agora, niveis)
            elif fonte[1] == "workday":
                resultados = coletar_workday(fonte[0], fonte[2], niveis)
            elif fonte[1] == "b3":
                resultados = coletar_b3(fonte[0], niveis)
            elif fonte[1] == "brave":
                resultados = coletar_workday_pela_brave(fonte[0], fonte[2], chave_api, niveis)
            else:
                resultados = coletar_fonte_oficial(fonte)
            vagas.extend(resultados)
        except (HTTPException, OSError, ValueError, LookupError, TypeError, AttributeError,
                OverflowError, subprocess.TimeoutExpired) as erro:
            falha = diagnosticar(erro)
            if isinstance(erro, HTTPError):
                erro.close()
        return vagas, falha, round((perf_counter() - iniciado) * 1000, 2)

    with ThreadPoolExecutor(max_workers=6) as executor:
        lotes = list(executor.map(coletar_fonte, consultas))
        if recuperar:
            falhas = {normalizar_texto(fonte[0]): erro for (_, fonte), (_, erro, _) in zip(consultas, lotes)
                      if erro and not isinstance(fonte, str) and fonte[1] not in ("pagina", "brave-web")}
            extras = []
            for empresa, url, integrado in sites:
                erro = falhas.get(normalizar_texto(empresa))
                if not integrado or not erro:
                    continue
                if chave_api:
                    extras.append((f"{empresa} (Brave)", (empresa, "brave-web", url)))
                elif not any(codigo in erro for codigo in ("429", "403", "401")):
                    extras.append((f"{empresa} (página pública)", (empresa, "pagina", url)))
            consultas.extend(extras)
            lotes.extend(executor.map(coletar_fonte, extras))
    if recuperar:
        publicas = {}
        for (_, fonte), (vagas, _, _) in zip(consultas, lotes):
            if isinstance(fonte, str) or fonte[1] not in ("pagina", "brave-web"):
                continue
            for url, _, cargo, empresa, _, _, trecho in vagas:
                if url not in publicas or len(trecho) > len(publicas[url]["trecho"]):
                    publicas[url] = dict(empresa=empresa, cargo=cargo, url=url, trecho=trecho, origem=fonte[1])
        relatorio["sugestoes"] = list(publicas.values())
        if recuperar == "ia" and publicas:
            relatorio["triagem"] = nvidia.triar_publicacoes(relatorio["sugestoes"])
            if autorizacao:
                aviso = avaliar_sugestoes(relatorio["sugestoes"], criterios, autorizacao)
                if aviso:
                    erros.append(aviso)
                    relatorio["triagem"] += " " + aviso
        erros.append(f"{len(publicas)} sugestões para conferir no histórico.")
    with closing(conectar_banco()) as banco, banco:
        banco.execute("BEGIN IMMEDIATE")
        chaves_conhecidas = chaves_vagas_salvas(banco)
        links_para_conferir = set()
        for (nome_fonte, fonte), (vagas, erro, tempo_ms) in zip(consultas, lotes):
            provedor, identificador = ("gupy", fonte) if isinstance(fonte, str) else fonte[1:]
            contagem = dict(received=len(vagas), title=0, location=0, undated=0,
                          period=0, rating=0, profile=0, duplicates=0, added=0)
            relatorio["sources"].append(dict(label=nome_fonte, provider=provedor, identifier=identificador,
                                          error=erro, elapsed_ms=tempo_ms, counts=contagem))
            if erro:
                erros.append(f"Consulta incompleta: {nome_fonte} ({erro}).")
            for vaga in vagas:
                url, id_externo, cargo, empresa, localizacao, data_original, descricao = vaga
                if provedor in ("brave-web", "pagina"):
                    if url not in links_para_conferir:
                        links_para_conferir.add(url)
                        relatorio["review_links"].append((empresa, cargo, url))
                        contagem["undated"] += 1
                    else:
                        contagem["duplicates"] += 1
                    continue
                detalhes = []
                registro = (empresa, cargo, url)
                motivo, publicacao = filtrar_vaga(cargo, localizacao, data_original, descricao,
                                                provedor, criterios, inicio, agora, detalhes)
                if motivo:
                    relatorio["decisions"].append((*registro, "Descartada", " ".join(detalhes)))
                    contagem[motivo] += 1
                    if motivo == "undated":
                        sem_data += 1
                        if provedor in {"workday", "brave", "b3", "gupy"} and url not in links_para_conferir:
                            links_para_conferir.add(url)
                            relatorio["review_links"].append((empresa, cargo, url))
                    if motivo == "rating":
                        abaixo_do_minimo += 1
                    continue
                vaga_com_data = (url, id_externo, cargo, empresa, localizacao, publicacao.isoformat(), descricao)
                inserida = inserir_vaga(banco, vaga_com_data, chaves_conhecidas)
                if inserida:
                    lacuna = comparar_perfil(cargo, descricao, perfil)[0] if perfil is not None else ""
                    id_vaga = banco.execute("SELECT last_insert_rowid()").fetchone()[0]
                    relatorio["added_job_ids"].append(id_vaga)
                    if lacuna:
                        contagem["profile"] += 1
                        para_revisao += 1
                        relatorio["decisions"].append((*registro, "Revisar", lacuna))
                    novas += 1
                    contagem["added"] += 1
                else:
                    relatorio["decisions"].append((*registro, "Duplicata", "Vaga já registrada."))
                    duplicadas += 1
                    contagem["duplicates"] += 1
        if autorizacao:
            incluidas = 0
            for item in relatorio["sugestoes"]:
                if item.get("media", 0) < LIMITE_IA:
                    continue
                dados = (item["url"], None, item["cargo"], item["empresa"], "", None, item["trecho"])
                if inserir_vaga(banco, dados, chaves_conhecidas):
                    banco.execute("UPDATE jobs SET nota_radar=?, nota_ia=?, ia_na_busca=1 WHERE url=?",
                                  (item["radar"], item["ia"], item["url"]))
                    incluidas += 1
                    novas += 1
            resumo = f"{incluidas} novas em Aderentes – Análise IA."
            relatorio["triagem"] = relatorio.get("triagem", "") + " " + resumo
            erros.append(resumo)
        salvar_relatorio_busca(banco, agora, horas, relatorio)
    if not consultas:
        return "Adicione uma fonte oficial em Parâmetros de busca para começar a busca automática."
    if chave_api and relatorio["added_job_ids"]:
        vinculadas = 0
        for id_vaga in relatorio["added_job_ids"][:10]:
            try:
                vinculadas += vincular_vaga_linkedin(buscar_vaga_por_id(id_vaga), chave_api) == "linked"
            except (HTTPException, OSError, ValueError, LookupError, TypeError, AttributeError):
                erros.append("A consulta de links do LinkedIn foi interrompida.")
                break
        erros.append(f"{vinculadas} links do LinkedIn encontrados.")
    if perfil is not None:
        erros.insert(0, f"{para_revisao} novas para revisão por lacunas no currículo.")
    return f"{novas} novas · {duplicadas} já registradas · {sem_data} sem data verificável · {abaixo_do_minimo} abaixo do mínimo ou sem evidência. " + " ".join(erros)
