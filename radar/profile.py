import io
import re
from pathlib import PurePath
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from .matching import EXPRESSOES_ANALISE_DE_DADOS, EXPRESSOES_VISUALIZACAO
from .text import contem_termo, listar_linhas_unicas, normalizar_texto


MAX_UPLOAD = 5 * 1024 * 1024
MAX_TEXT = 60_000
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Expressões de atividade e domínio. Ferramentas isoladas não comprovam a função.
ATIVIDADES = {
    "Regras de negócio e motores de decisão": (
        "parametrização de regras", "parametrizar regras", "configuração de regras",
        "parametrizar as regras", "configurar regras", "configurar as regras",
        "ajuste de regras de negócio", "manutenção de regras de negócio",
        "motor de decisão", "motores de decisão", "motor de regras", "decision engine",
        "políticas de crédito", "regras de decisão",
    ),
    "Contabilidade": (
        "contabilidade", "contábil", "contábeis", "accounting", "contador", "contadora",
        "conciliação contábil", "fechamento contábil", "escrituração", "balanço patrimonial",
    ),
    "Análise de dados": (
        "análise de dados", "analista de dados", "ciência de dados", "data analyst",
        "data analytics", "data scientist", "exploração de dados", "análises de dados",
        "análises para identificação de oportunidades de negócio",
        *EXPRESSOES_ANALISE_DE_DADOS,
    ),
    "Engenharia e integração de dados": (
        "engenharia de dados", "engenheiro de dados", "data engineer", "pipelines de dados",
        "integração de dados", "cargas de dados", "processos de etl",
    ),
    "Business intelligence e visualização": (
        "business intelligence", "analista de bi", "criação de dashboards", "painéis gerenciais",
        "visualização de dados", "desenvolvimento de dashboards", "construção de dashboards",
        *EXPRESSOES_VISUALIZACAO,
    ),
    "Automação de processos": (
        "automação de processos", "automatização de processos", "automatizar processos",
        "desenvolvimento de robôs", "automação de rotinas",
    ),
}
SECAO_ATIVIDADES = re.compile(
    r"^(?:responsabilidades|atribuicoes|atividades|o que voce vai fazer|"
    r"como sera seu dia a dia|principais desafios|what you.ll do|responsibilities)\b|"
    r"\bsendo responsavel por\s*:"
)
SECAO_SEGUINTE = re.compile(
    r"^(?:requisitos|qualificac\w*|requirements|qualifications|diferenciais|"
    r"beneficios|sobre a empresa|informacoes adicionais|o que esperamos)\b"
)
INICIO_ATRIBUICAO = re.compile(
    r"^(?:(?:voce vai|ira|devera)\s+)?(?:atuar|apoiar|analisar|realizar|"
    r"desenvolver|parametrizar|configurar|implementar|coordenar|acompanhar|"
    r"automatizar|construir|criar|produzir|gerenciar|conduzir|elaborar|testar|"
    r"monitorar|configuracao|parametrizacao|desenvolvimento|implantacao|"
    r"criacao|construcao|automacao|monitoramento|analise|fechamento|conciliacao)\b"
)


def extrair_perfil(nome, dados):
    ext = PurePath(nome).suffix.lower()
    if not dados or len(dados) > MAX_UPLOAD:
        raise ValueError("Selecione um arquivo de até 5 MB.")
    try:
        if ext == ".txt":
            codec = "utf-16" if dados.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            texto = dados.decode(codec)
        elif ext == ".docx":
            with ZipFile(io.BytesIO(dados)) as arquivo:
                documento = arquivo.getinfo("word/document.xml")
                if documento.file_size > 2 * MAX_UPLOAD:
                    raise ValueError("O conteúdo do documento excede o limite.")
                xml = ElementTree.fromstring(arquivo.read(documento))
            texto = "\n".join("".join(node.text or "" for node in linha.iter(WORD_NS + "t"))
                              for linha in xml.iter(WORD_NS + "p"))
        elif ext == ".pdf":
            texto = extrair_pdf(dados)
        else:
            raise ValueError("Use um arquivo PDF, DOCX ou TXT.")
    except (UnicodeError, BadZipFile, ElementTree.ParseError, KeyError, RuntimeError) as erro:
        raise ValueError("O arquivo não pôde ser lido. Confira o formato ou exporte como TXT (UTF-8).") from erro
    paginas = texto if ext == ".pdf" else [texto]
    paginas = [pagina.replace("\x00", "").strip() for pagina in paginas]
    if not any(c.isalpha() for pagina in paginas for c in pagina):
        raise ValueError("Nenhum texto encontrado. Use um documento com texto selecionável.")
    if sum(map(len, paginas)) > MAX_TEXT:
        raise ValueError("O perfil excede o limite de 60 mil caracteres.")
    return paginas, ext == ".pdf"


def extrair_pdf(dados):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError as erro:
        raise ValueError("Para importar PDF, instale pypdf no Python do Radar ou exporte o perfil como DOCX ou TXT.") from erro
    try:
        pdf = PdfReader(io.BytesIO(dados))
        if pdf.is_encrypted or len(pdf.pages) > 20:
            raise ValueError("Use um PDF sem senha com até 20 páginas.")
        return [pagina.extract_text() or "" for pagina in pdf.pages]
    except PyPdfError as erro:
        raise ValueError("O PDF não pôde ser lido. Exporte novamente ou envie um TXT.") from erro


def evidencias(linhas, *, todas=False):
    encontrados = {}
    for linha in linhas:
        for atividade, termos in ATIVIDADES.items():
            if (todas or atividade not in encontrados) and any(contem_termo(linha, termo) for termo in termos):
                encontrados.setdefault(atividade, []).append(linha[:500])
    return encontrados


def analisar_curriculo(paginas, numeradas):
    atividades = {}
    cobertura = []
    for numero, pagina in enumerate(paginas, 1):
        tem_texto = any(c.isalpha() for c in pagina)
        if numeradas:
            cobertura.append(tem_texto)
        if not tem_texto:
            continue
        linhas = []
        for linha in pagina.splitlines():
            linha = linha.strip()
            if not linha:
                continue
            # Linhas de PDF podem partir palavras-chave e frases no meio do parágrafo.
            if (numeradas and linhas and linha[0].islower()
                    and linhas[-1][-1] not in ".!?;" and len(linhas[-1]) + len(linha) < 500):
                linhas[-1] += " " + linha
            else:
                linhas.append(linha)
        por_atividade = evidencias(dict.fromkeys(linhas), todas=True)
        for atividade, trechos in por_atividade.items():
            atividades.setdefault(atividade, []).extend(
                {"texto": trecho, "pagina": numero if numeradas else None} for trecho in trechos
            )
    return atividades, cobertura


def trechos_do_perfil(valor):
    """Aceita perfis importados antes do registro de múltiplas evidências."""
    if isinstance(valor, str):
        return [{"texto": valor, "pagina": None}]
    return valor


def atividades_da_vaga(cargo, descricao):
    linhas = descricao.splitlines()
    responsabilidades = []
    em_atividades = False
    for indice, linha in enumerate(linhas):
        normalizada = normalizar_texto(linha).lstrip(" -*•")
        if SECAO_ATIVIDADES.search(normalizada):
            em_atividades = True
        elif SECAO_SEGUINTE.match(normalizada):
            em_atividades = False
        if em_atividades and linha.strip():
            responsabilidades.append(indice)
    if not responsabilidades:
        for indice, linha in enumerate(linhas):
            normalizada = normalizar_texto(linha).lstrip(" -*•")
            if SECAO_SEGUINTE.match(normalizada):
                break
            if INICIO_ATRIBUICAO.match(normalizada):
                responsabilidades.append(indice)
    por_atividade = {}
    for indice in responsabilidades:
        for atividade in evidencias([linhas[indice]]):
            por_atividade.setdefault(atividade, []).append(indice)
    no_titulo = evidencias([cargo])
    return no_titulo, por_atividade


def comparar_perfil(cargo, descricao, perfil):
    """Retorna o motivo de exclusão, as evidências e as linhas associadas."""
    no_titulo, na_vaga = atividades_da_vaga(cargo, descricao)
    linhas = descricao.splitlines()
    pares = [(atividade, linhas[indices[0]].strip()[:500], trechos_do_perfil(perfil[atividade]))
             for atividade, indices in na_vaga.items() if atividade in perfil]
    destaques = {indice for atividade, indices in na_vaga.items() if atividade in perfil for indice in indices}
    faltam = no_titulo.keys() - perfil.keys()
    if "Contabilidade" in na_vaga and "Contabilidade" not in perfil:
        faltam.add("Contabilidade")
    if faltam:
        return "Sem evidência no currículo para " + ", ".join(sorted(faltam)) + ".", pares, destaques
    if not pares:
        return "Nenhuma atribuição em comum com o currículo foi identificada. Revise a vaga manualmente.", [], set()
    return "", pares, destaques
