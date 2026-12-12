import re
from functools import lru_cache
import unicodedata
from html import unescape
from html.parser import HTMLParser


def listar_linhas_unicas(valor):
    """Extrai linhas preenchidas e remove duplicatas, preservando a ordem."""
    return list(dict.fromkeys(linha.strip() for linha in valor.splitlines() if linha.strip()))


def normalizar_texto(valor):
    """Ignora diferenças de caixa e acentos nas comparações de texto."""
    return "".join(caractere for caractere in unicodedata.normalize("NFKD", valor.casefold()) if not unicodedata.combining(caractere))


def contem_termo(texto, termo):
    """Verifica se um termo aparece com limites de palavra."""
    return bool(padrao_termo(termo).search(normalizar_texto(texto)))


@lru_cache(maxsize=512)
def padrao_termo(termo):
    """Reutiliza expressões de critérios sem guardar descrições nem currículos."""
    return re.compile(r"(?<!\w)" + re.escape(normalizar_texto(termo)) + r"(?!\w)")


class Description(HTMLParser):
    def __init__(self, html):
        """Inicializa o analisador e processa o HTML recebido."""
        super().__init__()
        self.parts = []
        self.feed(unescape(html))

    def handle_starttag(self, tag, attrs):
        """Insere separadores para manter as quebras entre blocos de texto."""
        if tag in {"br", "p", "li", "div", "h1", "h2", "h3", "h4", "ul"}:
            self.parts.append("\n")

    def handle_data(self, dados):
        """Acumula o texto encontrado na descrição HTML."""
        self.parts.append(dados)


def extrair_texto_html(html):
    """Converte a descrição HTML em texto organizado por linhas."""
    return "\n".join(listar_linhas_unicas("".join(Description(html).parts)))
