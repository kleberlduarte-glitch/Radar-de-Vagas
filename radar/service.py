import re
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .b3 import SITE_B3, ler_anuncio_b3
from .contexto import obter_contexto
from .brave_context import recuperar_contexto_brave
from .config import CRITERIOS_EDITAVEIS, LABELS, SEARCH_PERIODS, chave_busca_linkedin
from .criteria import identificar_painel, site_integrado, sites_de_carreira, ler_criterios, salvar_criterios, carregar_configuracao
from .database import (
    buscar_vaga_por_id, cadastrar_vaga_manual, definir_aderencia_manual, definir_candidatura,
    importar_vaga_b3_aderente, ler_perfil, marcar_busca_executada, salvar_contexto_brave,
    salvar_origem_linkedin, salvar_perfil,
)
from .discovery import buscar_vagas
from .identity import identificar_vaga_b3, padronizar_url, validar_url_vaga_linkedin
from .linkedin import vincular_vaga_linkedin
from .matching import aceita_senioridade
from .profile import analisar_curriculo, extrair_perfil
from .providers import interpretar_fontes
from .text import listar_linhas_unicas, normalizar_texto


criteria_lock = Lock()


def cadastrar_empresa(fields):
    company = fields.get("company", "").strip()
    url = fields.get("url", "").strip()
    if not company or "|" in company or len(company.splitlines()) != 1:
        raise ValueError("Informe o nome da empresa em uma única linha, sem o caractere |.")
    if url and "://" not in url:
        url = "https://" + url
    sites_de_carreira(f"{company} | {url}")

    with criteria_lock:
        carregar_configuracao()
        values = ler_criterios()
        name = normalizar_texto(company)
        if all(normalizar_texto(item) != name for item in values["empresas"]):
            values["empresas"].append(company)
        links = sites_de_carreira("\n".join(values["sites_carreira"]))
        if not any(normalizar_texto(empresa) == name and link == url for empresa, link in links):
            painel = identificar_painel(url)
            values["fontes"] = [
                f"{empresa} | {provedor} | {codigo}"
                for empresa, provedor, codigo in interpretar_fontes("\n".join(values["fontes"]))
                if normalizar_texto(empresa) != name or (provedor, codigo) == painel
            ]
        values["sites_carreira"] = [
            f"{empresa} | {link}" for empresa, link in links if normalizar_texto(empresa) != name
        ] + [f"{company} | {url}"]
        salvar_criterios(values)
    return f"Site de {company} salvo."



def executar_acao(path, fields, upload=None):
    """Encaminha cada ação da interface à operação correspondente."""
    if path == "/analisar-brave":
        vaga = buscar_vaga_por_id(int(fields["id"]))
        if vaga is None:
            raise ValueError("Vaga não encontrada.")
        chave = chave_busca_linkedin()
        if not chave:
            raise ValueError("Configure BRAVE_SEARCH_API_KEY para consultar o contexto na Brave.")
        try:
            fontes = obter_contexto(vaga, chave, recuperar_contexto_brave)
        except HTTPError as error:
            if error.code in {400, 401, 402, 403}:
                raise ValueError(f"Confira a chave e o acesso ao LLM Context no plano da Brave (HTTP {error.code}).") from error
            if error.code == 429:
                raise ValueError("A Brave atingiu o limite de consultas. Tente novamente mais tarde.") from error
            raise ValueError(f"A Brave não concluiu a consulta (HTTP {error.code}).") from error
        except (OSError, ValueError) as error:
            raise ValueError("Não foi possível receber o contexto da Brave.") from error
        salvar_contexto_brave(vaga["id"], fontes)
        return "Contexto atualizado." if fontes else "A Brave não encontrou trechos públicos para esta consulta."
    if path == "/importar-b3":
        partes = urlsplit(fields["url"])
        codigo = identificar_vaga_b3(fields["url"])
        if partes.scheme != "https" or partes.netloc != "vagas.b3.com.br" or not codigo:
            raise ValueError("Selecione um anúncio válido da B3.")
        url = SITE_B3 + partes.path
        try:
            cargo, local, data, descricao = ler_anuncio_b3(url)
        except (OSError, ValueError) as error:
            raise ValueError("Não foi possível ler o anúncio da B3. Confira se ele ainda está publicado.") from error
        importar_vaga_b3_aderente((padronizar_url(url), f"b3:{codigo}", cargo, "B3", local, data, descricao))
        return f"{cargo} foi incluída em Aderentes com avaliação manual."
    if path == "/importar-perfil":
        if upload is None or fields.get("origem") not in {"Currículo", "LinkedIn"}:
            raise ValueError("Selecione a origem e o arquivo do perfil.")
        nome, dados = upload
        atividades, cobertura = analisar_curriculo(*extrair_perfil(nome, dados))
        if not atividades:
            raise ValueError("Nenhuma atividade reconhecida. Confira se o arquivo descreve suas experiências.")
        salvar_perfil({"origem": fields["origem"], "atividades": atividades, "cobertura": cobertura})
        return "Perfil importado. Confira as evidências antes de buscar vagas."
    if path == "/remover-perfil":
        salvar_perfil(None)
        return "Perfil removido."
    if path in {"/buscar", "/buscar-portais"}:
        hours = int(fields.get("horas", "24"))
        if hours not in SEARCH_PERIODS:
            raise ValueError("Escolha um período disponível.")
        perfil = ler_perfil()
        modo = fields.get("recuperar", "")
        autorizacao = None
        if modo == "avaliar":
            resumo = fields.get("perfil_busca", "").strip()
            if fields.get("consentir_busca") != "sim" or not 0 < len(resumo) <= 8000:
                raise ValueError("Revise o perfil e autorize a análise nesta busca.")
            autorizacao = dict(acao="lote", autorizar="sim", perfil=resumo, modelo=fields.get("modelo_busca"))
            modo = "ia"
        result = buscar_vagas(carregar_configuracao(), horas=hours, usar_brave=fields.get("brave") == "1",
                              recuperar=modo, autorizacao=autorizacao,
                              perfil=perfil["atividades"] if perfil else None)
        marcar_busca_executada()
        return result
    if path == "/cadastro-empresa":
        return cadastrar_empresa(fields)
    if path == "/remover-site":
        empresa = fields["empresa"]
        if site_integrado(empresa):
            raise ValueError("Este portal faz parte das integrações do Radar.")
        nome = normalizar_texto(empresa)
        with criteria_lock:
            carregar_configuracao()
            values = ler_criterios()
            for chave in ("sites_carreira", "fontes"):
                values[chave] = [
                    linha for linha in values[chave]
                    if normalizar_texto(linha.split("|", 1)[0].strip()) != nome
                ]
            salvar_criterios(values)
        return f"Site de {empresa} removido."
    if path == "/adicionar-parametro":
        key = fields.get("categoria")
        item = fields.get("item", "").strip()
        if key not in CRITERIOS_EDITAVEIS or key in {"limite", "gupy"}:
            raise ValueError("Escolha uma lista de parâmetros.")
        if not item or len(item.splitlines()) != 1:
            raise ValueError("Informe um item por vez.")
        with criteria_lock:
            carregar_configuracao()
            values = ler_criterios()
            if any(normalizar_texto(current) == normalizar_texto(item) for current in values[key]):
                return "Esse item já está na lista."
            values[key].append(item)
            salvar_criterios(values)
        return f"Item adicionado a {LABELS[key]}."
    if path == "/palavras-gupy":
        with criteria_lock:
            carregar_configuracao()
            values = ler_criterios()
            values["gupy"] = listar_linhas_unicas(fields["gupy"])
            salvar_criterios(values)
        return "Palavras-chave da Gupy salvas."
    if path == "/criterios":
        values = {key: fields[key].strip() for key in CRITERIOS_EDITAVEIS if key != "gupy"}
        if not values["limite"].isdigit() or not 0 <= int(values["limite"]) <= 100:
            raise ValueError("Informe um percentual entre 0 e 100.")
        with criteria_lock:
            carregar_configuracao()
            atuais = ler_criterios()
            atuais.update({
                key: int(value) if key == "limite" else listar_linhas_unicas(value)
                for key, value in values.items()
            })
            if "gupy" in fields:
                atuais["gupy"] = listar_linhas_unicas(fields["gupy"])
            salvar_criterios(atuais)
        return "Critérios salvos. A próxima busca usará esta configuração."
    if path == "/aderencia":
        choices = {
            "sim": (1, "Vaga marcada como aderente ao perfil."),
            "nao": (0, "Vaga movida para o Histórico de Vagas."),
            "automatica": (None, "Avaliação automática restaurada."),
        }
        choice = fields.get("profile_fit")
        if choice not in choices:
            raise ValueError("Escolha uma avaliação válida.")
        profile_fit, notice = choices[choice]
        definir_aderencia_manual(int(fields["id"]), profile_fit)
        return notice
    if path == "/candidatura":
        definir_candidatura(int(fields["id"]), fields["applied"] == "1")
        return "Candidatura atualizada."
    if path == "/candidatura-linkedin":
        url = fields.get("linkedin_url", "").strip()
        salvar_origem_linkedin(int(fields["id"]), validar_url_vaga_linkedin(url) if url else None,
                     fields.get("applied_from_linkedin") == "1")
        return "Informações do LinkedIn salvas."
    if path == "/buscar-linkedin":
        api_key = chave_busca_linkedin()
        if not api_key:
            raise ValueError("Configure BRAVE_SEARCH_API_KEY para ativar a busca de anúncios do LinkedIn.")
        job = buscar_vaga_por_id(int(fields["id"]))
        if job is None:
            raise ValueError("Vaga não encontrada.")
        try:
            status = vincular_vaga_linkedin(job, api_key)
        except HTTPError as error:
            reason = {
                400: "A Brave recusou os parâmetros da busca.",
                401: "A Brave recusou a autenticação. Confira a chave configurada.",
                402: "Confira os créditos e a cobrança no painel da Brave.",
                403: "Confira se a chave tem acesso ao plano Search no painel da Brave.",
                422: "A Brave recusou os parâmetros da busca.",
                429: "A Brave atingiu um limite de uso. Confira o painel ou tente mais tarde.",
            }.get(error.code, "A Brave não conseguiu processar a busca.")
            return f"{reason} (HTTP {error.code})"
        except (TimeoutError, URLError):
            return "O Radar não conseguiu se conectar à Brave ou a consulta excedeu o tempo de espera."
        except (OSError, ValueError):
            return "O Radar não conseguiu ler a resposta da Brave."
        return {
            "linked": "Link do LinkedIn encontrado e salvo.",
            "already_linked": "Esta vaga já tem um link do LinkedIn.",
            "no_jobs": "A Brave não retornou links de anúncios individuais do LinkedIn para esta vaga.",
            "mismatch": "A Brave retornou anúncios do LinkedIn, mas nenhum confirmou o cargo e a empresa.",
            "ambiguous": "A Brave retornou mais de um anúncio com o mesmo cargo e empresa.",
        }[status]
    if path == "/adicionar":
        title, company, description = (fields[key].strip() for key in ("title", "company", "description"))
        if not title or not aceita_senioridade(title, listar_linhas_unicas(carregar_configuracao()["senioridade"])):
            raise ValueError("Informe um cargo com uma das senioridades configuradas.")
        if not company or not description:
            raise ValueError("Preencha empresa e descrição.")
        count = cadastrar_vaga_manual((padronizar_url(fields["url"]), None, title, company, fields["location"].strip(), None, description))
        return "Vaga adicionada." if count else "Esta vaga já está na lista."
    raise ValueError("Ação desconhecida.")
