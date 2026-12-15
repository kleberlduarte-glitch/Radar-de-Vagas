# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

O Radar de Carreira atende profissionais de qualquer nível de senioridade que buscam emprego e precisam decidir onde se candidatar e acompanhar suas candidaturas.

## Product Purpose

Três objetivos têm o mesmo peso para o produto.

1. Encontrar o maior número possível de vagas relevantes para o perfil e os critérios da pessoa.
2. Ajudar a escolher onde se candidatar, explicando a aderência entre o currículo e os requisitos da vaga.
3. Organizar as candidaturas e acompanhar seus resultados.

## Positioning

O Radar reúne anúncios de vários portais, elimina duplicatas e compara os requisitos com o perfil no próprio computador. A pessoa pode consultar as competências em comum, as lacunas e os trechos do currículo que ajudam a interpretar a nota antes de registrar uma candidatura.

## Operating Context

A aplicação roda localmente e abre no navegador. A pessoa define cargos, senioridade, locais e competências. Pode importar o currículo ou o PDF do perfil do LinkedIn. Depois da busca, pode consultar as vagas, marcar candidaturas e comparar resultados no painel. O histórico ajuda a entender quais fontes trouxeram vagas e por que certos anúncios ficaram de fora.

## Capabilities and Constraints

- A busca em portais requer internet. A coleta direta funciona sem chaves da Brave ou da NVIDIA.
- O cálculo da nota original de aderência é local. Perfil, vagas e histórico ficam em um banco SQLite no computador da pessoa.
- A integração opcional com a Brave consulta informações públicas sem enviar o currículo.
- A NVIDIA é opcional. A triagem pública classifica links sem currículo. A comparação individual e em lote exige autorização para compartilhar o perfil revisado, uma vez por lote de até quatro vagas.
- A lista Aderentes – Análise IA reúne vagas disponíveis com média de pelo menos 75%, atribuindo pesos iguais ao Radar e à NVIDIA. A indicação com asterisco diferencia avaliações feitas na busca a partir de trechos públicos.
- A importação de PDFs depende da biblioteca opcional `pypdf`.

## Evidence on Hand

- `README.md` e `LEIA-ME.md` descrevem o uso, as fontes e a privacidade.
- `radar/matching.py` contém a lógica de aderência. `radar/views.py` monta as páginas a partir de `layout.html`.

## Product Principles

- Tratar a senioridade como critério de busca configurável e contemplar profissionais em diferentes etapas da carreira.
- Ampliar a cobertura sem contar anúncios repetidos como novas oportunidades.
- Explicar a nota com evidências que a pessoa possa conferir.
- Dar ao acompanhamento das candidaturas a mesma importância que à busca e à avaliação das vagas.
- Preservar o processamento local do currículo e distinguir consultas externas de operações locais.
