# Radar de Carreira | Mapa do código

Versão 1.5.0 · Guia de manutenção local · [Manual de uso](LEIA-ME.md)

Este mapa acompanha o código-fonte local. O número da versão corresponde a `APP_VERSION`. Os ZIPs anteriores podem não incluir os recursos descritos.

**Comece pelo sintoma.** A tabela aponta o primeiro arquivo a abrir e o ponto seguinte a conferir. Use Ctrl+F para localizar uma função neste mapa e procure por `def nome_da_funcao` no arquivo indicado. Os links abrem os arquivos do projeto.

[Pastas e arquivos](#pastas-e-arquivos) · [Fluxos](#fluxos) · [Dados](#dados) · [Catálogo de funções](#catalogo) · [Manutenção e testes](#manutencao)

| Quero investigar ou mudar | Comece aqui | Depois confira |
|---|---|---|
| Uma vaga não apareceu | [discovery.py](radar/discovery.py) → `buscar_vagas` e `filtrar_vaga` | Histórico de buscas → Motivos por vaga. Se o anúncio nem chegou ao filtro, examine o coletor. |
| Média ausente ou vaga fora da lista de IA | [nvidia.py](radar/nvidia.py) → [web.py](radar/web.py) | Confira o par de notas, a candidatura e o arquivamento em `jobs`. |
| Portal novo sem resultados | [recovery.py](radar/recovery.py) → [discovery.py](radar/discovery.py) | Confira o modo escolhido e os campos `sugestoes` e `triagem` do histórico. |
| A nota parece errada | [matching.py](radar/matching.py) → `calcular_aderencia` | Catálogo, sinônimos, pesos, listas de competências e `listar_pendencias_aderencia`. |
| A nota é boa, mas a vaga ficou pendente | [profile.py](radar/profile.py) → `comparar_perfil` | [views.py](radar/views.py) → `montar_pagina` e o valor de `jobs.profile_fit`. |
| O site aparece como manual | [criteria.py](radar/criteria.py) → `identificar_painel` | `fontes_automaticas`, `listar_sites_de_carreira` e o ramo do provedor em `discovery.py`. |
| O link não funciona no simulador | [simulation.py](radar/simulation.py) → `consultar_link` | O suporte à coleta e a leitura de um link individual são caminhos distintos. |
| A mesma vaga aparece duas vezes | [identity.py](radar/identity.py) → `chaves_identificacao_vaga` | [database.py](radar/database.py) → `chaves_vagas_salvas` e `inserir_vaga`. |
| Um campo não salva | [views.py](radar/views.py) → `montar_parametros` | Nome do campo, associação ao formulário, rota em `service.py`, chaves em `config.py` e JSON ativo. |
| Ajustar cores, espaçamento ou telas pequenas | [layout.html](layout.html) | Classes e HTML gerados por [views.py](radar/views.py). |
| O Radar não abre | [Iniciar.cmd](Iniciar.cmd) → [app.py](app.py) | Rode `python app.py` no terminal e confira o endereço impresso por `iniciar_servidor`. |

## Pastas e arquivos

```text
Radar-de-Vagas/
├── Iniciar.cmd                 Inicia o código local com py ou python
├── app.py                      Lê --abrir e chama iniciar_servidor
├── testar_nvidia.py            Teste opcional com vaga fictícia e API real
├── Radar-de-Vagas.url          Atalho para o servidor na porta 8765
├── layout.html                 Estrutura da página, CSS e marcadores de conteúdo
├── criterios-padrao.json       Valores distribuídos para novas instalações
├── criterios.json              Preferências da instalação local padrão
├── vagas.sqlite3               Banco da instalação local padrão
├── test_radar.py               Testes com banco temporário
├── LEIA-ME.md                  Manual de uso
├── LEIA-ME_MAPS.md             Este guia
├── radar/                      Pacote Python da aplicação
│   ├── __init__.py             Identifica o pacote
│   ├── web.py, service.py      Servidor e ações dos formulários
│   ├── views.py                Páginas, cartões, gráficos e JavaScript
│   ├── config.py, criteria.py  Constantes, parâmetros e fontes
│   ├── discovery.py            Orquestração da busca e filtros
│   ├── simulation.py           Teste individual por link ou texto
│   ├── matching.py, profile.py Nota e comparação com o currículo
│   ├── database.py             SQLite, histórico e avaliações
│   ├── identity.py, text.py    Identidade das vagas e tratamento de texto
│   ├── providers.py            Gupy, Greenhouse, Ashby e Lever
│   ├── career_portals.py       Bradesco e outras integrações diretas
│   ├── b3.py, workday.py       Coletores especializados
│   ├── linkedin.py             Correspondência com anúncios do LinkedIn
│   ├── contexto.py             Contrato de consulta e associação local de fontes
│   ├── nvidia.py               Cliente NVIDIA NIM, classificação e notas
│   ├── recovery.py             Links públicos e anúncios JobPosting
│   └── brave_context.py        Fontes públicas para contextualizar a vaga
├── portatil/
│   ├── gerar.py                Monta o ZIP com Python e pypdf
│   └── iniciar_radar.py        Define a pasta de dados e executa app.py
├── Radar-de-Carreira-1.5.0-Orbita-Portatil-Windows-x64.zip
└── __pycache__/                Cache gerado pelo Python, também em subpastas
```

O ZIP é um produto da compilação. Edite os arquivos-fonte e gere o pacote novamente. O ZIP tem estrutura própria, com `Abrir Radar.cmd`, `iniciar_radar.py` e a pasta `Python/`. Os links para test_radar.py e portatil/gerar.py funcionam na árvore do projeto. Esses arquivos de desenvolvimento ficam fora do ZIP.

## Fluxos

### Da abertura à tela

1. [app.py](app.py) lê os argumentos e chama [web.iniciar_servidor](radar/web.py). O servidor escuta em `127.0.0.1`, prepara o banco e, com `--abrir`, abre o navegador. Se a porta estiver ocupada, essa opção permite escolher outra porta local.
2. `Handler.do_GET` interpreta `/?view=...`, carrega configuração, perfil e os registros necessários para a tela. Exemplos de valores de `view` são `parametros`, `revisar`, `historico` e `dashboard`.
3. `views.montar_pagina` prepara o conteúdo e substitui `%%APP_NAME%%` e `%%CONTENT%%` em [layout.html](layout.html).
4. `Handler.do_POST` confere origem, tamanho e token. Normalmente chama `service.executar_acao` e redireciona com HTTP 303. A simulação responde em JSON diretamente em `web.py`.

### Do botão à ação

| Rota POST | Onde seguir a execução |
|---|---|
| `/buscar`, `/buscar-portais` | `executar_acao` → `buscar_vagas` → `salvar_relatorio_busca` |
| `/criterios` | Grava as listas e a nota mínima. A Gupy entra na mesma gravação quando o campo é enviado. |
| `/cadastro-empresa`, `/remover-site` | Cadastro de sites, separado da gravação dos quatro blocos. |
| `/adicionar-parametro`, `/palavras-gupy` | Rotas mantidas em `service.py`. O atalho atual de inclusão altera a lista no navegador até o usuário salvar. |
| `/simular` | `Handler.do_POST` → `simulation.simular` → `filtrar_vaga` → comparação com perfil, se aplicável. |
| `/importar-perfil`, `/remover-perfil` | Leitura do arquivo, extração de atividades e `salvar_perfil`. |
| `/adicionar`, `/importar-b3` | Cadastro manual ou importação específica da B3. |
| `/aderencia`, `/candidatura`, `/candidatura-linkedin` | Alteram a avaliação, a candidatura ou a origem no registro da vaga. |
| `/buscar-linkedin`, `/analisar-brave` | Busca de anúncio correspondente ou de contexto público. |
| `/nvidia` | `web.processar_ia` trata teste, desativação, avaliação individual e lote. A resposta é JSON. |
| `/buscar` com `recuperar=avaliar` | `service.executar_acao` verifica consentimento e perfil antes de enviar a autorização a `discovery.buscar_vagas`. |

### Da fonte ao resultado

```text
criteria.fontes_automaticas + termos da Gupy
  → discovery.buscar_vagas → coletar_fonte → coletor específico
  → filtrar_vaga
      ├─ Reprovada → registra o primeiro filtro que falhou e seus motivos
      └─ Aprovada → comparar_perfil, se houver currículo
          → database.inserir_vaga
              ├─ Já conhecida → duplicata
              └─ Nova → salva, inclusive se houver lacuna curricular
  → database.salvar_relatorio_busca
  → views.montar_pagina recalcula a classificação para exibição
```

**Contrato do coletor.** Cada anúncio chega como uma tupla de sete campos, nesta ordem. Trocar duas posições pode produzir resultados errados mesmo quando o programa inicia normalmente.

```python
(url, id_externo, cargo, empresa, localizacao, data_original, descricao)
```

- Use um identificador estável, como `cornerstone:bradesco:95798`. O formato do provedor também orienta a interpretação da data.
- Para fontes com horário, informe ISO 8601 com fuso. Para fontes que fornecem somente o dia, confira a lista de provedores em `filtrar_vaga`. Nesses casos o Radar compara dias no fuso de São Paulo.
- O filtro verifica senioridade, cargo ou palavras, localização, data, período e aderência. Alguns coletores restringem a listagem ou a leitura de detalhes antes dessa etapa.
- A comparação com o currículo pode gerar revisão. A nota mínima, duas competências identificadas e ao menos uma competência profissional continuam sendo exigidas na busca automática.
- A simulação usa os campos em edição e para no primeiro filtro reprovado. Quando encontra um link já salvo, usa a cópia local. Ela não grava vagas, não verifica se o coletor encontrará o anúncio na próxima busca e não aplica a decisão manual já salva.

### Da análise à lista de IA

1. `views.barra_ia` reúne de um a quatro IDs da mesma lista. `GET /?view=analise-ia&id=1&id=2` abre a prévia local com o perfil compartilhado e as descrições editáveis.
2. `POST /nvidia` exige o token local. A análise requer autorização e o modelo ativo. `web.processar_ia` calcula a nota local com a descrição salva. A NVIDIA recebe os textos revisados, sem a nota do Radar.
3. Na análise individual, `pontuar` interpreta a primeira linha da resposta. Em lote, `analisar_lote` confere o conjunto de IDs antes de gravar. Uma resposta fora de ordem é aceita. IDs ausentes, repetidos ou desconhecidos invalidam o lote. Uma nota nula deixa a vaga pendente.
4. `database.salvar_notas_ia` grava o par completo e limpa o indicador de análise na busca. `listar_vagas` calcula `media_ia` com divisão por 2,0. `view=aderentes-ia` exige média ≥ `LIMITE_IA` (75), exclui candidaturas e arquivamentos e ordena por média decrescente.

### Recuperação durante a busca

O formulário envia `recuperar`. O navegador guarda o modo na aba e solicita nova autorização a cada envio de perfil.

| Valor | Caminho |
|---|---|
| Vazio | Coletores habituais. Com Brave, Workday tenta confirmar os anúncios encontrados no índice. |
| `publico` | Para portais sem coletor, lê a página e, se habilitada, consulta a Brave. Para integrações com erro, usa a Brave ou tenta a página quando o erro permite. |
| `ia` | Acrescenta triagem de até 24 sugestões públicas sem currículo. |
| `avaliar` | O serviço converte para `ia` com autorização explícita. `avaliar_sugestoes` seleciona anúncios novos com trecho e nota local calculável e envia lotes de até quatro. |

A recuperação ocorre antes da transação de escrita. Nesse caminho, o Radar insere apenas sugestões com média ≥ 75%, sem exigir a data de publicação ou repetir os filtros da coleta direta. O anúncio recebe `ia_na_busca=1` e pode ter descrição parcial. A lista exibe o asterisco. O histórico mantém os links para conferência e pode incluir notas de sugestões abaixo do corte.


## Dados

| Instalação | Onde procurar |
|---|---|
| Código local | Por padrão, `vagas.sqlite3` e `criterios.json` ao lado de `app.py`. |
| Portátil | `%LOCALAPPDATA%\Radar de Carreira\Dados`. O inicializador define `RADAR_DB` antes de carregar o aplicativo. |
| Banco alternativo | `RADAR_DB` aponta para o arquivo SQLite. O JSON editável fica **na mesma pasta do banco**. Para um teste isolado, escolha outra pasta, além de outro nome de banco. |

`criteria.ler_criterios` combina os padrões com os valores salvos. Uma chave já existente no JSON ativo prevalece sobre o padrão. `carregar_configuracao` valida as listas, pode migrar dados antigos e entrega textos separados por linhas à interface. O limite é um inteiro no JSON e texto na configuração carregada.

| Tabela SQLite | Conteúdo e cuidados |
|---|---|
| `jobs` | Vagas, links, candidaturas e decisão manual. `profile_fit` nulo usa a classificação automática, 1 indica aprovação manual e 0 indica arquivamento manual. `applied` controla a candidatura separadamente. |
| `jobs` · avaliação | `preparar_banco` acrescenta `nota_radar` e `nota_ia` (0 a 100 ou nulo) e `ia_na_busca` (padrão 0). O parecer textual não é persistido. |
| `settings` | Pares de chave e valor, incluindo `perfil_curriculo`, `busca_executada` e possíveis valores antigos de configuração. |
| `search_history` | Horário, janela em horas e relatório JSON. `sources` guarda contagens, `added_job_ids` aponta para novas vagas, `review_links` lista links para conferência e `decisions` registra descartes, duplicatas e revisões. Relatórios antigos podem não ter todas as chaves. |
| `brave_context` | Fontes relacionadas por `job_id`, armazenadas em `fontes`. |

**Antes de alterar dados**, feche as instâncias que usam o banco e copie a pasta de dados para um local privado. Preserve o par banco e JSON. O perfil e as candidaturas contêm informações pessoais. A chave opcional `BRAVE_SEARCH_API_KEY` é lida do ambiente. Evite incluí-la no código, em relatórios ou no ZIP.

<a id="catalogo"></a>
## Catálogo de funções

Os nomes com ponto indicam métodos de uma classe ou funções internas. Cada tabela segue a ordem do arquivo. Os parâmetros aparecem na assinatura para facilitar a busca por quem chama cada função.


### [radar/web.py](radar/web.py)

HASH_SCRIPT_BUSCA é calculado a partir do script de views.py. Se o JavaScript parar de funcionar, confira também o cabeçalho Content-Security-Policy, o token e os IDs dos controles.

| Função ou classe | Responsabilidade |
|---|---|
| `ler_upload(content_type, body)` | Interpreta o formulário multipart do currículo e extrai o arquivo. |
| `class Handler` | Recebe as requisições HTTP do navegador local. |
| `carregar_selecao(ids)` | Confere os IDs e recupera cada vaga no banco. |
| `processar_ia(fields)` | Calcula as notas locais, associa respostas por ID e salva os pares completos. |
| `Handler.enviar_html(self, body, status=200)` | Envia uma resposta HTML com os cabeçalhos do servidor local. |
| `Handler.host_permitido(self)` | Verifica se o host corresponde aos endereços locais permitidos. |
| `Handler.do_GET(self)` | Carrega os dados e apresenta a lista solicitada na página inicial. |
| `Handler.do_POST(self)` | Valida a requisição e responde com JSON na simulação ou redireciona após a ação. |
| `class RadarServer` | Servidor HTTP local com atendimento em threads. |
| `RadarServer.server_bind(self)` | Impede que duas instâncias compartilhem a porta no Windows. |
| `iniciar_servidor(open_browser=False)` | Prepara o banco e inicia o servidor HTTP na interface local. |

### [radar/service.py](radar/service.py)

| Função ou classe | Responsabilidade |
|---|---|
| `cadastrar_empresa(fields)` | Atualiza empresa de interesse, endereço e vínculo com a fonte. |
| `executar_acao(path, fields, upload=None)` | Encaminha cada ação da interface à operação correspondente. |

### [radar/config.py](radar/config.py)

Confira APP_VERSION, DB, PORT, SEARCH_PERIODS, LABELS e CRITERIOS_EDITAVEIS. A porta padrão pode ser alterada com RADAR_PORT.

| Função ou classe | Responsabilidade |
|---|---|
| `chave_busca_linkedin()` | Lê a credencial opcional da Brave no ambiente. |

### [radar/criteria.py](radar/criteria.py)

| Função ou classe | Responsabilidade |
|---|---|
| `caminho_criterios()` | Localiza o JSON editável ao lado do banco de dados ativo. |
| `criterios_padrao()` | Carrega os critérios iniciais distribuídos com o aplicativo. |
| `ler_criterios()` | Combina o JSON padrão com as preferências da instalação. |
| `sites_de_carreira(value)` | Valida cada empresa e seu endereço HTTPS, preservando a URL original. |
| `identificar_painel(url)` | Identifica o provedor e o código do painel a partir do link público. |
| `fontes_automaticas(criterios)` | Reúne painéis cadastrados, fontes antigas e integrações do Radar. |
| `site_integrado(empresa)` | Indica se a fonte faz parte das integrações fornecidas com o Radar. |
| `listar_sites_de_carreira(criterios)` | Lista os atalhos e indica quais empresas entram na busca automática. |
| `salvar_criterios(values)` | Persiste os critérios em JSON por substituição atômica. |
| `carregar_configuracao()` | Migra critérios antigos quando necessário e carrega os valores validados. |

### [radar/discovery.py](radar/discovery.py)

A função interna `coletar_fonte` escolhe o coletor. Para investigar uma migração de portal, compare a URL de candidatura no site oficial com o painel resolvido por `identificar_painel`. Confira também os cadastros antigos em `fontes_automaticas`, que converte Greenhouse/nubank para Ashby e elimina consultas repetidas por provedor e painel. Consulte a [tabela de fontes e limitações](LEIA-ME.md#portais-externos).

Com Brave ativa, fontes manuais geram consultas `brave-web`. O Radar registra os links em `review_links`. Nos modos de recuperação, `sugestoes` também guarda a origem e o trecho. A classificação de links por si só não insere vagas.

A busca trabalha com até seis consultas simultâneas e grava vagas e relatório na mesma transação.

| Função ou classe | Responsabilidade |
|---|---|
| `filtrar_vaga(cargo, localizacao, data, descricao, provedor, criterios, inicio, agora, detalhes=None, etapas=None)` | Aplica os mesmos filtros a vagas coletadas e salvas. |
| `buscar_vagas(criterios, agora=None, horas=24, perfil=None, *, usar_brave=False, recuperar='', autorizacao=None)` | Orquestra a coleta, aplica os critérios e salva as vagas elegíveis. |
| `avaliar_sugestoes(sugestoes, criterios, autorizacao)` | Avalia apenas anúncios novos com evidência pública e nota local. |
| `buscar_vagas.coletar_fonte(consulta)` | Consulta uma fonte e retém os resultados obtidos antes de uma falha. |

### [radar/nvidia.py](radar/nvidia.py)

| Função | Responsabilidade |
|---|---|
| `estado()` e `executar(campos, vagas=None)` | Informam a disponibilidade e o modelo, testam a chave e controlam o envio. A chave permanece na memória do processo. |
| `testar` e `consultar` | Usam o endpoint fixo da NVIDIA sem seguir redirecionamentos. [testar_nvidia.py](testar_nvidia.py) reutiliza o teste sem abrir o banco. |
| `triar_publicacoes` | Classifica títulos e trechos por identificador, sem enviar currículo ou URLs como campos. |
| `validar_ids`, `analisar_lote` e `pontuar` | Validam a seleção, conferem a resposta e interpretam notas individuais. |

### [radar/recovery.py](radar/recovery.py)

`coletar_pagina` faz uma leitura HTTPS com IPv4 público e limite de 1.500.000 bytes. `Pagina` reconhece links do mesmo domínio e dados estruturados `JobPosting`. Não executa JavaScript nem segue redirecionamentos. Após HTTP 401, 403 ou 429 na integração, a recuperação sem Brave evita nova leitura da página.


### [radar/simulation.py](radar/simulation.py)

| Função ou classe | Responsabilidade |
|---|---|
| `consultar_link(link)` | Procura uma cópia salva antes de consultar um portal compatível. |
| `simular(fields, cfg, perfil, agora=None)` | Avalia link ou texto e retorna etapas, resultado e motivos sem persistir a vaga. |

### [radar/matching.py](radar/matching.py)

CATALOG e EXPRESSOES_POR_COMPETENCIA definem o vocabulário da nota. DIFERENCIAL identifica expressões de requisitos desejáveis.

| Função ou classe | Responsabilidade |
|---|---|
| `aceita_senioridade(cargo, niveis)` | Verifica termos no título. Lista vazia aceita todos os níveis. |
| `chave_competencia(termo)` | Agrupa grafias e expressões equivalentes sob uma chave de competência. |
| `classificar_inclusao(cargo, texto, criterios)` | Classifica a vaga conforme os termos de inclusão PcD encontrados. |
| `calcular_aderencia(descricao, criterios)` | Calcula a nota de aderência e retorna as competências e lacunas identificadas. |
| `listar_pendencias_aderencia(nota, competencias, criterios)` | Lista os critérios de aderência que a vaga ainda não atende. |
| `atende_criterios_aderencia(nota, competencias, criterios)` | Verifica se todos os critérios de aderência foram atendidos. |

### [radar/profile.py](radar/profile.py)

ATIVIDADES contém as expressões de reconhecimento. SECAO_ATIVIDADES, SECAO_SEGUINTE e INICIO_ATRIBUICAO delimitam as responsabilidades do anúncio.

| Função ou classe | Responsabilidade |
|---|---|
| `extrair_perfil(nome, dados)` | Seleciona a leitura de PDF, DOCX ou TXT e valida o conteúdo. |
| `extrair_pdf(dados)` | Extrai texto por página com pypdf. |
| `evidencias(linhas, *, todas=False)` | Relaciona linhas de texto às atividades reconhecidas pelo catálogo. |
| `analisar_curriculo(paginas, numeradas)` | Organiza atividades, trechos e cobertura do documento. |
| `trechos_do_perfil(valor)` | Aceita perfis importados antes do registro de múltiplas evidências. |
| `atividades_da_vaga(cargo, descricao)` | Localiza atividades no título e nas linhas de atribuições. |
| `comparar_perfil(cargo, descricao, perfil)` | Retorna a justificativa de revisão, os pares de evidências e as linhas para destaque. |

### [radar/database.py](radar/database.py)

| Função ou classe | Responsabilidade |
|---|---|
| `conectar_banco()` | Abre uma conexão SQLite que retorna registros acessíveis pelo nome da coluna. |
| `preparar_banco()` | Cria as tabelas necessárias sem alterar os registros existentes. |
| `chaves_vagas_salvas(db)` | Reúne as identidades de todas as vagas, independentemente da aba. |
| `inserir_vaga(db, job, known_keys)` | Grava uma vaga na transação atual e retorna quantas linhas foram inseridas. |
| `listar_vagas()` | Lê as vagas salvas para exibição no painel. |
| `salvar_relatorio_busca(db, started, hours, report)` | Grava o diagnóstico na mesma transação das vagas coletadas. |
| `consultar_historico(limit=20, period=None)` | Carrega as buscas mais recentes com seus diagnósticos. |
| `ler_configuracao_do_banco()` | Lê os metadados de busca e os critérios antigos usados na migração. |
| `marcar_busca_executada()` | Registra a execução da busca para definir o próximo período sugerido. |
| `ler_perfil()` | Recupera o perfil salvo ou retorna None. |
| `salvar_perfil(perfil)` | Atualiza ou remove o perfil local. |
| `definir_aderencia_manual(job_id, profile_fit)` | Salva a avaliação manual. NULL volta a usar a avaliação automática. |
| `definir_candidatura(job_id, applied)` | Atualiza a marcação de candidatura para a vaga indicada. |
| `salvar_origem_linkedin(job_id, url, applied_from_linkedin)` | Vincula o anúncio do LinkedIn e registra a origem da candidatura. |
| `cadastrar_vaga_manual(job)` | Grava uma vaga manual em uma transação própria. |
| `importar_vaga_b3_aderente(job)` | Salva o anúncio com avaliação manual, preservando candidaturas existentes. |
| `buscar_vaga_por_id(job_id)` | Recupera uma vaga pela chave primária local. |
| `salvar_notas_ia(job_id, radar, ia)` | Substitui as notas e informa se a vaga está na lista de IA. |
| `ler_contexto_brave(job_id)` | Lê as fontes já associadas à vaga. |
| `salvar_contexto_brave(job_id, fontes)` | Persiste as fontes de contexto consultadas. |
| `salvar_link_linkedin_encontrado(job_id, url)` | Registra o endereço confirmado pela busca de correspondências. |

### [radar/identity.py](radar/identity.py)

| Função ou classe | Responsabilidade |
|---|---|
| `padronizar_url(url)` | Padroniza o link da vaga para identificar anúncios duplicados. |
| `validar_url_vaga_linkedin(url)` | Aceita o endereço de um anúncio identificado do LinkedIn. |
| `identificar_vaga_b3(url)` | Extrai o código de um anúncio público da B3. |
| `chaves_identificacao_vaga(url, source_id=None)` | Identifica o anúncio pelo link e pelos códigos reconhecidos das fontes. |
| `converter_data_para_utc(raw)` | Converte uma data ISO 8601 com fuso explícito para UTC. |

### [radar/text.py](radar/text.py)

| Função ou classe | Responsabilidade |
|---|---|
| `listar_linhas_unicas(valor)` | Extrai linhas preenchidas e remove duplicatas, preservando a ordem. |
| `normalizar_texto(valor)` | Ignora diferenças de caixa e acentos nas comparações de texto. |
| `contem_termo(texto, termo)` | Verifica se um termo aparece com limites de palavra. |
| `class Description` | Analisador HTML usado para extrair texto legível. |
| `Description.__init__(self, html)` | Inicializa o analisador e processa o HTML recebido. |
| `Description.handle_starttag(self, tag, attrs)` | Insere separadores para manter as quebras entre blocos de texto. |
| `Description.handle_data(self, dados)` | Acumula o texto encontrado na descrição HTML. |
| `extrair_texto_html(html)` | Converte a descrição HTML em texto organizado por linhas. |

### [radar/providers.py](radar/providers.py)

| Função ou classe | Responsabilidade |
|---|---|
| `interpretar_fontes(value)` | Valida e separa empresa, provedor e painel de Greenhouse, Ashby ou Gupy. |
| `coletar_fonte_oficial(source)` | Consulta um painel oficial e converte os resultados para o formato interno. |
| `coletar_gupy(term, cutoff, board=None)` | Percorre os resultados públicos da Gupy para um termo de busca. |

### [radar/career_portals.py](radar/career_portals.py)

PORTAL_SOURCES reúne integrações fornecidas com o aplicativo. BRAZIL_TIME define o fuso usado nas datas locais.

| Função ou classe | Responsabilidade |
|---|---|
| `localizacao_no_sudeste(localizacao)` | Reconhece a localização regional genérica usada pelo Mercado Livre. |
| `ler_portal(url, cabecalhos=None, corpo=None, usar_tls_windows=False)` | Lê uma página pública com prazo e tamanho máximos. |
| `localizacao_mercado_livre(locais, descricao)` | Detalha a localização regional quando o anúncio declara o local de trabalho. |
| `ler_descricao_mercado_livre(url, cabecalhos)` | Extrai a descrição dos dados estruturados na página da vaga. |
| `coletar_mercado_livre(inicio, agora, local_pesquisado, niveis)` | Consulta a localização solicitada e obtém a descrição das vagas candidatas. |
| `coletar_bradesco()` | Usa a sessão anônima do portal para ler anúncios e datas de publicação. |
| `coletar_picpay(niveis)` | Lê o painel público e a descrição das vagas com a senioridade configurada no Oracle Recruiting. |
| `coletar_mastercard(inicio, agora, niveis)` | Lê a contagem e os anúncios do Brasil na listagem pública da Mastercard. |
| `coletar_caixa_vida(empresa, niveis)` | Lê a lista em `__NEXT_DATA__` e os campos `datePosted` e `description` no JSON-LD de cada anúncio com senioridade compatível. |
| `buscar_links_portal(empresa, portal, chave)` | Pesquisa no índice da Brave e restringe os links a HTTPS no mesmo host cadastrado. |
| `coletar_inhire(empresa, painel, niveis)` | Lê as vagas públicas e a primeira publicação no painel da Inhire. |
| `coletar_metlife(niveis)` | Lê os anúncios do filtro Brasil no portal oficial da MetLife. |
| `coletar_smartrecruiters(empresa, painel, inicio, agora, niveis)` | Consulta anúncios brasileiros e detalha as vagas com a senioridade configurada dentro do período. |

### [radar/b3.py](radar/b3.py)

| Função ou classe | Responsabilidade |
|---|---|
| `identificar_painel_b3(url)` | Reconhece a página de listagem integrada da B3. |
| `class DetalhesB3` | Lê apenas o cargo, a localização e a descrição no HTML do anúncio. |
| `DetalhesB3.__init__(self, pagina)` | Inicia a leitura do HTML e prepara os campos. |
| `DetalhesB3.handle_starttag(self, tag, atributos)` | Reconhece o início dos campos e os blocos de texto. |
| `DetalhesB3.handle_endtag(self, tag)` | Controla o aninhamento e encerra o campo atual. |
| `DetalhesB3.handle_data(self, dados)` | Acumula o conteúdo do campo em leitura. |
| `DetalhesB3.texto(self, campo)` | Devolve o texto extraído para um campo. |
| `ler_anuncio_b3(url)` | Lê cargo, local, data e descrição de uma vaga da B3. |
| `coletar_b3(empresa, niveis)` | Percorre a listagem pública e lê a data na descrição das vagas com a senioridade configurada. |

### Mudanças da 1.5.0

O tema Órbita fica em `layout.html`. Em `radar/views.py`, LOGO_ORBITA contém o símbolo em SVG e cabecalho_lista calcula os indicadores da lista. O menu recolhe em telas de até 760 px.

- O formulário envia **brave=1** somente quando marcado. O serviço passa usar_brave ao coletor. A chave sozinha não inicia consultas.
- Cada item de sources no JSON de search_history.report recebe elapsed_ms medido com perf_counter. A tela deriva as taxas de counts.received e counts.added. Não há migração de tabelas.
- Workday conserva o primeiro total positivo e avança pelo tamanho recebido. Página vazia prematura, repetição, anúncios expirados e limite de 100 páginas geram diagnóstico parcial. Para HTTP 429, 502, 503 e 504 há uma nova tentativa após 3 segundos ou o prazo numérico indicado até 10 segundos. Prazos maiores ou em formato de data encerram a consulta.
- [contexto.py](radar/contexto.py) define ProvedorContexto. O adaptador Brave recebe apenas cargo, empresa e chave. A associação de URLs ocorre localmente. Para uma futura integração OpenAI de contexto, implemente o contrato com credencial própria, opção explícita e testes simulados. A comparação semântica de currículos exigirá um contrato separado.
- text.padrao_termo mantém até 512 padrões compilados. A pontuação usa frases já normalizadas. Na coleta, só as vagas novas passam pela comparação de perfil.

### [radar/workday.py](radar/workday.py)

PAINEIS_PILOTO relaciona hosts e painéis aceitos. CAMINHO_VAGA valida o caminho do anúncio.

| Função ou classe | Responsabilidade |
|---|---|
| `identificar_workday(url)` | Reconhece um painel Workday suportado pelo endereço cadastrado. |
| `ler_painel(host, caminho, corpo=None)` | Consulta a API pública do painel e devolve os dados JSON. |
| `ler_vaga_workday(empresa, host, caminho)` | Converte a resposta de detalhes no formato de vaga usado pelo Radar. |
| `coletar_workday(empresa, host, niveis)` | Percorre a listagem pública e lê os anúncios com senioridade. |
| `coletar_workday_pela_brave(empresa, host, chave_api, niveis)` | Localiza anúncios no índice da Brave e confirma os dados no Workday. |

### [radar/linkedin.py](radar/linkedin.py)

| Função ou classe | Responsabilidade |
|---|---|
| `extrair_palavras_titulo(value)` | Normaliza pontuação, marcação e a abreviação de senioridade. |
| `titulo_corresponde(title, company, location)` | Compara o título da vaga com o resultado encontrado. |
| `encontrar_vaga_linkedin(title, company, location, api_key)` | Procura anúncios indexados e aceita somente uma correspondência de título e empresa. |
| `pesquisar_brave(consulta, chave_api, **opcoes)` | Retorna os resultados da busca Web da Brave. |
| `vincular_vaga_linkedin(job, api_key)` | Tenta associar um único anúncio à vaga e informa o estado da operação. |

### [radar/brave_context.py](radar/brave_context.py)

| Função ou classe | Responsabilidade |
|---|---|
| `recuperar_contexto_brave(consulta, chave)` | Recupera fontes públicas usando somente cargo e empresa. |

### [radar/views.py](radar/views.py)

O JavaScript fica em SCRIPT_INDICADOR_BUSCA. atualizar recalcula o resumo e sinaliza duplicatas, limpar invalida a simulação e modo alterna link e texto. No histórico, filtrar pesquisa as decisões e mostrar exibe lotes de 50. O evento submit do simulador envia os campos atuais com fetch.

| Função ou classe | Responsabilidade |
|---|---|
| `escapar_html(value)` | Escapa valores dinâmicos para uso no HTML. |
| `montar_formulario(action, content, cls='', *, upload=False)` | Monta um formulário POST com o token da sessão. |
| `montar_botao(label, cls='')` | Cria um botão de envio com o rótulo escapado. |
| `montar_campos_ocultos(values)` | Preserva dados de contexto em campos ocultos de formulários. |
| `montar_opcoes(choices, selected)` | Cria opções de seleção e marca o valor atual. |
| `destacar_termos(text, terms)` | Destaca competências preservando a grafia original e escapando o texto. |
| `montar_descricao_vaga(descricao, competencias, destaques)` | Gera o texto da vaga com destaques. |
| `montar_relacoes_com_curriculo(pares)` | Exibe pares de trechos da vaga e do perfil. |
| `link_analise_brave(job, individual=True)` | Cria um link para a análise contextual da vaga. |
| `resumo_para_ia` e `montar_ia` | Preparam o perfil, a configuração e a revisão de uma ou mais vagas. |
| `selecionar_ia` e `barra_ia` | Associam as caixas ao formulário de seleção. |
| `montar_recuperadas` | Mostra as sugestões dentro do histórico de buscas. |
| `montar_analise_brave(vaga, fontes, perfil)` | Apresenta fontes externas e evidências do perfil. |
| `faixa_de_nota(pct)` | Devolve a faixa de nota usada pelos filtros da interface. |
| `url_do_painel(band, filters)` | Gera o endereço do painel preservando os filtros preenchidos. |
| `termos_do_painel(row)` | Identifica a empresa, as competências e as lacunas associadas à vaga. |
| `filtrar_vagas_do_painel(rows, filters)` | Mantém as vagas que atendem a todas as seleções do painel. |
| `opcoes_de_filtro_do_painel(rows, band, mode, filters)` | Gera filtros combináveis com contagens e barras por competência e lacuna. |
| `montar_vaga_do_painel(row, new_ids, context)` | Mostra uma vaga na tabela com seus motivos e descrição expansível. |
| `montar_grafico_publicacoes(adherent, applied)` | Compara as contagens pela data de publicação dos anúncios. |
| `montar_grafico_competencias(rows, band, mode, facets)` | Lista as competências mais frequentes na seleção do painel. |
| `montar_painel(rows, band, filters, history)` | Gera o resumo interativo e a lista de vagas com os filtros selecionados. |
| `montar_historico(history, period=None)` | Exibe buscas, contagens por fonte, motivos por vaga e links para verificar. |
| `montar_cadastro_empresa(cfg)` | Gera o cadastro e a lista de sites com o tipo de consulta. |
| `montar_parametros(cfg, perfil=None, hours=24)` | Monta resumo, simulador, blocos de edição e botão de gravação. |
| `montar_parametros.campo(key)` | Gera o controle de um critério e seu texto de ajuda. |
| `montar_parametros.bloco(numero, titulo, resumo, corpo)` | Cria uma seção expansível da tela de parâmetros. |
| `montar_trecho_perfil(trecho)` | Exibe o trecho do currículo e sua página quando disponível. |
| `montar_perfil(cfg, jobs, perfil, hours)` | Monta a importação de currículo, atividades e comparação de vagas salvas. |
| `montar_sobre()` | Apresenta o guia de uso da versão instalada. |
| `montar_menu(view)` | Agrupa as páginas e expande o grupo da página atual. |
| `montar_menu.link(key, label)` | Cria uma entrada de navegação e marca a página atual. |
| `montar_pagina(cfg, jobs, notice='', view='aderentes', hours=168, band='', dashboard_filters=None, history=(), history_period=None, perfil=None, analise_brave=None, vaga_ia=None)` | Aplica os filtros de apresentação e compõe o HTML da página. |

### [test_radar.py](test_radar.py)

| Função ou classe | Responsabilidade |
|---|---|
| `class TestRadar` | Agrupa testes automatizados em ambiente temporário. |
| `TestRadar.setUp(self)` | Cria banco temporário e redireciona os módulos de dados durante cada teste. |
| `TestRadar.test_parametros(self)` | Verifica níveis aceitos, limites de palavra e gravação de parâmetros. |
| `TestRadar.test_simulacao(self)` | Testa aprovação, rejeição e ausência de alterações persistentes. |
| `TestRadar.test_link(self, coleta)` | Testa uma resposta simulada do Bradesco e um endereço incompatível. |
| `TestRadar.test_revisao(self, coleta, *_)` | Confere classificação, duplicatas, motivos, histórico e telas de revisão. |
| `TestNvidia` | Confere autorização, preservação da chave em falhas, prévia e médias. |
| `TestRadar.test_lote_ia` e `test_lista_ia` | Verificam envio único do perfil, associação por ID, corte e ordenação. |
| `TestRadar.test_analise_na_busca` | Verifica inclusão com 75%, exclusão com 74,5% e indicação de origem. |

### [portatil/gerar.py](portatil/gerar.py)

| Função ou classe | Responsabilidade |
|---|---|
| `gerar_pacote_portatil()` | Reúne código, documentação, interpretador e dependências no ZIP para Windows x64. |

<a id="manutencao"></a>
## Manutenção e testes

### 1. Rastrear uma vaga ausente

Use a requisição **95798 do Bradesco** como exemplo de diagnóstico. Uma nova consulta ao portal depende de o anúncio ainda estar publicado.

1. Procure o código em **Histórico de buscas → Motivos por vaga** na execução correta. Se aparecer como duplicata, procure também nas candidaturas e nas vagas arquivadas.
2. Se a fonte estiver incompleta, confira `sources[].error` no relatório e o coletor `career_portals.coletar_bradesco`. O identificador esperado é `cornerstone:bradesco:95798`. A ausência no histórico individual também pode indicar um relatório antigo ou uma vaga aprovada sem pendências.
3. Para reproduzir o problema original, abra **Parâmetros de busca → Simular uma vaga**, informe o título `Data Engineer III`, localização, data e descrição. Teste com e sem o termo `III` na senioridade, mantendo a lista preenchida e os demais valores iguais. Não salve as alterações de diagnóstico.
4. Se o resultado mudar antes do cálculo da nota, examine `aceita_senioridade` e `filtrar_vaga`. Se a nota passar e houver revisão, veja `atividades_da_vaga` e `comparar_perfil`.
5. Se a vaga estiver salva e não aparecer na aba esperada, examine os filtros de exibição em `montar_pagina`. Uma mudança de perfil pode alterar a classificação exibida sem reescrever o relatório antigo.

Consulta opcional e somente de leitura. Abra o banco correto em uma ferramenta SQLite e execute na aba de SQL. Substitua o identificador para conferir outra vaga.

```sql
SELECT id, title, company, published, applied, profile_fit, url
FROM jobs
WHERE source_id = 'cornerstone:bradesco:95798'
   OR url LIKE '%/requisition/95798%';
```

### 2. Criar um parâmetro

- Para editar apenas os valores de um campo existente, use a tela de parâmetros.
- Para uma nova lista, defina a chave em `criterios-padrao.json` e em `config.LABELS`. Confira se ela deve entrar em `CRITERIOS_EDITAVEIS`. O carregador atual trata apenas `limite` como número.
- Em `views.montar_parametros`, inclua a dica e posicione o campo no bloco correto. O atributo `form="filtros"` associa os controles externos ao formulário. Confira o resumo, o atalho de inclusão e as regras de duplicidade no JavaScript.
- Verifique a rota `/criterios` em `service.py`. Implemente a condição na função que realmente decide o resultado. Para uma regra comum à busca e à simulação, prefira `discovery.filtrar_vaga`.
- Se criar um novo motivo, sincronize a contagem em `buscar_vagas` e as colunas de `montar_historico`. Teste também um JSON antigo sem a nova chave.

### 3. Adicionar um portal

1. Confira se o endereço já é aceito por `criteria.identificar_painel`. Um painel compatível pode precisar apenas de cadastro na interface.
2. Teste primeiro a recuperação genérica. Se precisar de uma integração direta nova, implemente o coletor com o contrato de sete campos. Verifique paginação, data, ID, localização e tratamento de falhas. Quando houver pré-filtro de nível, reutilize `aceita_senioridade`.
3. Registre o provedor em `criteria.py` e no despacho de `discovery.buscar_vagas.coletar_fonte`. Atualize o endereço apresentado por `listar_sites_de_carreira`. Para uma integração fixa, confira também `PORTAL_SOURCES`.
4. Se a integração aceitar links individuais, valide o domínio e o formato do caminho em `simulation.consultar_link`. Atualize o texto de ajuda do simulador. Use `identity.py` para reconciliar variantes do mesmo anúncio.
5. Teste com respostas locais controladas, incluindo página vazia, anúncio repetido, data ausente e falha no meio da coleta.

### 4. Rodar e validar uma alteração

Abra o PowerShell na pasta que contém `app.py`. Veja a versão do Python instalada e execute os testes da aplicação.

```powershell
python --version
python -m compileall -q app.py radar portatil test_radar.py
python -m unittest -v test_radar
```

Para testar a interface com dados novos, use uma **nova janela do PowerShell** na raiz do projeto. O exemplo cria uma pasta exclusiva em TEMP e abre o Radar em outra porta. Feche o processo com Ctrl+C e feche essa janela para descartar as variáveis de ambiente da sessão. Os arquivos de teste permanecem no caminho exibido.

```powershell
$pastaTeste = Join-Path $env:TEMP ("Radar-Teste-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $pastaTeste
$env:RADAR_DB = Join-Path $pastaTeste "vagas.sqlite3"
$env:RADAR_PORT = "18765"
python app.py --abrir
```

Esse isolamento separa os arquivos locais. O botão **Buscar vagas** ainda pode consultar portais externos. Para um teste sem rede, escolha **Preencher manualmente** no simulador. Os testes de `test_radar.py` usam dados temporários e respostas simuladas.

### 5. Entregar uma nova versão

Antes de preparar o commit, confira `git status --short`. As pastas locais `.agents/`, `.claude/` e `.impeccable/` estão ignoradas na raiz. O documento `PRODUCT.md` e os módulos Python continuam versionáveis.

- Confira a versão em `radar/config.py`, o manual e as referências neste mapa. Ao incluir um módulo, registre a função de entrada e quem a chama.
- Teste a instalação limpa e a migração de uma cópia dos dados antigos. Mudanças de esquema devem passar por `database.preparar_banco`.
- Para gerar o portátil, use Python x64 no Windows com `pypdf` instalado. O comando abaixo substitui o ZIP de distribuição. Guarde a versão anterior se precisar voltar a ela.

```powershell
python portatil/gerar.py
python -m zipfile -t Radar-de-Carreira-1.5.0-Orbita-Portatil-Windows-x64.zip
```

- Confira se os novos arquivos entraram no pacote. O gerador inclui os módulos Python diretamente em `radar/`. Arquivos adicionais e subpastas precisam de inclusão explícita.
- Confirme que o ZIP contém os padrões e a documentação, sem o banco pessoal, o JSON ativo, currículos ou credenciais.
