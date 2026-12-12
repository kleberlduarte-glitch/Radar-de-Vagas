import re

from .text import padrao_termo, contem_termo, listar_linhas_unicas, normalizar_texto


CATALOG = """SQL|NoSQL|Python|RPA|Power BI|Tableau|DAX|Power Query|Snowflake|AWS|Athena|Glue|SAS|Excel|Git|Jira|Kanban|Scrum|FICO DMP|Homologação|Levantamento de requisitos|Automação de processos|Análise de dados|Políticas de crédito|Databricks|Data warehouse|Arquitetura de dados|Processamento em lote|Contratos de dados|Linhagem de dados|Qualidade de dados|Monitoramento de pipelines|Gestão de incidentes|Roadmap|Gestão de produtos de dados|ETL|ELT|IA generativa|APIs|Machine learning|Estatística|Governança de dados|Modelagem de dados|Visualização de dados|Inglês avançado|Inglês fluente""".split("|")

def aceita_senioridade(cargo, niveis):
    return not niveis or any(contem_termo(cargo, nivel) for nivel in niveis)


EXPRESSOES_ANALISE_DE_DADOS = (
    "analytics voltadas para negócios", "analytics voltado para negócios",
    "analytics de negócios", "business analytics",
)
EXPRESSOES_VISUALIZACAO = ("datavis", "ferramentas de Datavis", "data visualization", "data visualisation")
EXPRESSOES_POR_COMPETENCIA = {
    "analise de dados": ("Análise de dados", *EXPRESSOES_ANALISE_DE_DADOS),
    "visualizacao de dados": ("Visualização de dados", *EXPRESSOES_VISUALIZACAO),
}
COMPETENCIA_POR_EXPRESSAO = {
    normalizar_texto(expressao): chave
    for chave, expressoes in EXPRESSOES_POR_COMPETENCIA.items()
    for expressao in expressoes
}
DIFERENCIAL = r"desejave|diferencia|nice to have|preferred"


def chave_competencia(termo):
    chave = normalizar_texto(termo)
    return COMPETENCIA_POR_EXPRESSAO.get(chave, chave)


def classificar_inclusao(cargo, texto, criterios):
    """Classifica a vaga conforme os termos de inclusão PcD encontrados."""
    termos_pcd = listar_linhas_unicas(criterios["inclusao"])
    for secao in [cargo, *texto.splitlines()]:
        if not any(contem_termo(secao, termo) for termo in termos_pcd):
            continue
        if re.search(r"\bexclusiv[ao]s?\b", normalizar_texto(secao)):
            return "Exclusiva PcD"
        if re.search(r"\bafirmativ[ao]s?\b", normalizar_texto(secao)):
            return "Afirmativa PcD"
    if any(contem_termo(f"{cargo}\n{texto}", termo) for termo in termos_pcd):
        return "Menção a PcD"
    return ""


def calcular_aderencia(descricao, criterios):
    """Calcula a nota de aderência e retorna as competências e lacunas identificadas."""
    profissionais = listar_linhas_unicas(criterios["competencias"])
    complementares = listar_linhas_unicas(criterios["complementares"])
    termos = {chave_competencia(t): t for t in CATALOG + complementares + profissionais}
    pesos = {}
    peso = 0
    for linha in re.split(r"\n|;\s*", descricao):
        texto_normalizado = normalizar_texto(linha)
        if re.search(r"requisitos|qualificac|requirements|qualifications|obrigatorios|experiencia e conhecimentos", texto_normalizado):
            peso = 3
        if re.search(r"^beneficios|^etapas|^sobre a empresa|^(?:informacoes adicionais|additional information)", texto_normalizado):
            peso = 0
        frases = re.split(r"(?<=[.!?])\s+", texto_normalizado)
        if len(frases) == 1 and re.search(DIFERENCIAL, texto_normalizado):
            peso = 1
        for frase in frases:
            peso_frase = 1 if re.search(DIFERENCIAL, frase) else peso
            for chave, termo in termos.items():
                expressoes = EXPRESSOES_POR_COMPETENCIA.get(chave, (termo,))
                if any(padrao_termo(expressao).search(frase) for expressao in expressoes):
                    pesos[chave] = max(peso_frase, pesos.get(chave, 0))
    if not any(pesos.values()):
        pesos = dict.fromkeys(pesos, 1)
    valores_do_perfil = {chave_competencia(t): 1 for t in profissionais}
    for termo in complementares:
        valores_do_perfil.setdefault(chave_competencia(termo), 0.5)
    peso_total = sum(pesos.values())
    nota = None
    if peso_total:
        pontos = sum(peso * valores_do_perfil.get(chave, 0) for chave, peso in pesos.items())
        nota = round(100 * pontos / peso_total)
    competencias = [termos[chave] for chave in pesos]
    lacunas = [
        termos[chave] for chave, peso in pesos.items()
        if peso and valores_do_perfil.get(chave, 0) < 1
    ]
    return nota, competencias, lacunas


def listar_pendencias_aderencia(nota, competencias, criterios):
    """Lista os critérios de aderência que a vaga ainda não atende."""
    if nota is None:
        return ["O radar não reconheceu competências na descrição para calcular a nota."]
    pendencias = []
    minimo = int(criterios["limite"])
    if nota < minimo:
        pendencias.append(f"A nota ficou abaixo do mínimo de {minimo}%.")
    if len(competencias) < 2:
        pendencias.append(f"A descrição contém {len(competencias)} das 2 competências identificáveis exigidas.")
    profissionais = {normalizar_texto(termo) for termo in listar_linhas_unicas(criterios["competencias"])}
    if profissionais.isdisjoint(normalizar_texto(termo) for termo in competencias):
        pendencias.append("Nenhuma competência identificada consta no perfil profissional cadastrado.")
    return pendencias


def atende_criterios_aderencia(nota, competencias, criterios):
    """Verifica se todos os critérios de aderência foram atendidos."""
    return not listar_pendencias_aderencia(nota, competencias, criterios)
