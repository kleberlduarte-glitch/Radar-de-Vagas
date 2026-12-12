"""Contrato para provedores de contexto público. Nenhum provedor recebe o perfil."""
from dataclasses import dataclass
from typing import Protocol, TypedDict


@dataclass(frozen=True)
class ConsultaPublica:
    title: str
    company: str


class Fonte(TypedDict):
    url: str
    titulo: str
    trechos: list[str]
    mesma_vaga: bool


class ProvedorContexto(Protocol):
    def __call__(self, consulta: ConsultaPublica, chave: str) -> list[Fonte]: ...


def obter_contexto(vaga, chave: str, provedor: ProvedorContexto) -> list[Fonte]:
    from .identity import chaves_identificacao_vaga

    consulta = ConsultaPublica(vaga["title"], vaga["company"])
    fontes = provedor(consulta, chave)
    identidades = chaves_identificacao_vaga(vaga["url"], vaga["source_id"])
    if vaga["linkedin_url"]:
        identidades.update(chaves_identificacao_vaga(vaga["linkedin_url"]))
    for fonte in fontes:
        fonte["mesma_vaga"] = not identidades.isdisjoint(chaves_identificacao_vaga(fonte["url"]))
    return sorted(fontes, key=lambda fonte: fonte["mesma_vaga"], reverse=True)[:5]
