# Radar de Carreira

O Radar de Carreira reúne vagas de diferentes portais, compara os requisitos dos anúncios com o seu perfil e ajuda você a decidir onde se candidatar. A aplicação roda no seu computador e abre no navegador.

## Como funciona

1. **Defina o que procura.** Escolha cargos, senioridade, locais e competências. Se quiser, importe seu currículo ou o PDF do seu perfil do LinkedIn.
2. **Busque vagas em vários portais.** O Radar consulta fontes como Gupy, Greenhouse e Ashby, aplica seus filtros e evita salvar anúncios repetidos.
3. **Entenda a nota de aderência.** Veja quais competências do anúncio correspondem ao seu perfil, quais faltam e quais trechos do currículo ajudam a avaliar a vaga.
4. **Acompanhe as candidaturas.** Marque as vagas para as quais se candidatou e consulte o painel para comparar resultados. O histórico mostra quantas vagas cada fonte trouxe e por que alguns anúncios ficaram de fora.

## Dados e privacidade

O Radar calcula a nota localmente e guarda o perfil, as vagas e o histórico em um banco SQLite no seu computador. A busca de anúncios requer internet. A integração opcional com a Brave permite procurar anúncios em portais sem coleta direta, localizar links do LinkedIn e consultar informações públicas sobre uma vaga sem enviar o currículo.

## Como iniciar

Com **Python 3.10 ou superior** instalado, abra `Iniciar.cmd` no Windows ou execute o comando abaixo na pasta do projeto.

```bash
python app.py --abrir
```

Para importar PDFs, instale a biblioteca opcional com `python -m pip install pypdf`.

Veja [como consultar portais externos e interpretar buscas sem resultados](LEIA-ME.md#portais-externos). A coleta direta funciona sem chaves da Brave ou da OpenAI.

[Manual de uso](LEIA-ME.md) · [Mapa do código e guia de manutenção](LEIA-ME_MAPS.md)
