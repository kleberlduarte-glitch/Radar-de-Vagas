"""Teste opcional do Radar com uma vaga fictícia, sem acesso ao banco."""
import getpass
import json
import os
import sys
from urllib.error import HTTPError, URLError
from radar.nvidia import testar


def diagnostico(erro):
    resumo = f"HTTP {erro.code}."
    try:
        dados = json.loads(erro.read(8192))
    except (ValueError, OSError):
        return resumo + " Sem detalhes em JSON."
    # Mostrar apenas mensagens locais, nunca o conteúdo bruto da resposta.
    mensagem = json.dumps(dados).lower()
    for trecho, motivo in (
        ("invalid api key", "A API indicou chave inválida."),
        ("expired", "A resposta indica expiração."),
        ("authorization failed", "Authorization failed — autorização negada para a solicitação."),
        ("insufficient permissions", "A API indicou permissões insuficientes."),
        ("model not found", "Modelo não encontrado."),
    ):
        if trecho in mensagem:
            return resumo + " " + motivo
    return resumo + " Sem motivo reconhecido."


def main():
    chave = os.getenv("NVIDIA_API_KEY", "").strip()
    if not chave and sys.stdin.isatty():
        chave = getpass.getpass("Chave NVIDIA (oculta, apenas para este teste): ").strip()
    if not chave:
        sys.exit("NVIDIA_API_KEY ausente. Execute em um terminal interativo.")
    if (not chave.isascii() or not chave.isprintable() or " " in chave
            or chave.count("nvapi-") > 1 or chave.startswith(("'", '"'))):
        sys.exit("Confira a colagem. Cole apenas a chave, uma vez, sem aspas nem espaços.")
    try:
        texto = testar(chave)
    except HTTPError as erro:
        sys.exit(diagnostico(erro))
    except (URLError, OSError):
        sys.exit("Falha de conexão ou tempo limite excedido.")
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        sys.exit("Resposta inesperada. Verifique o modelo e o formato.")
    if not texto:
        sys.exit("O modelo não retornou texto.")
    print(texto)


if __name__ == "__main__":
    main()
