# Radar de Carreira

[Mapa do código e guia de manutenção](LEIA-ME_MAPS.md)

O Radar de Carreira é um painel local para encontrar vagas de diferentes níveis de senioridade, comparar os requisitos dos anúncios com as competências do seu perfil e acompanhar candidaturas em um só lugar.

[Análise com IA](#análise-com-ia) · [Portais externos](#portais-externos) · [Mapa da aplicação](#mapa-da-aplicação) · [Guia de versionamento](#guia-de-versionamento) · [Plano da versão 2.0](#plano-da-versão-20)

## O que o Radar faz

| Área | O que você consegue fazer |
| --- | --- |
| Busca de vagas | Consultar Greenhouse, Ashby, Gupy e portais de carreira integrados. Filtrar por período, cargo, localização e aderência. O SQLite evita registros duplicados. |
| Aderência | Ver a nota, as competências reconhecidas, as lacunas e a explicação da classificação. |
| Análise com IA | Selecionar até quatro vagas, revisar o perfil uma vez e comparar as notas da NVIDIA e do Radar. |
| Dashboard | Consultar vagas novas, aderentes e candidaturas marcadas. Combinar filtros de empresa, competência, lacuna e faixa de nota. |
| Listas | Acessar vagas salvas, afirmativas para PcD, empresas de interesse e vagas para revisão. |
| Empresas e critérios | Cadastrar portais, identificar painéis da Gupy e da Greenhouse pelo link e editar cargos, locais, palavras-chave, competências e nota mínima. |
| Candidaturas | Adicionar vagas por link, marcar candidaturas e registrar o LinkedIn como origem. A busca opcional de links do LinkedIn depende de uma chave da Brave Search API. |
| Histórico | Revisar as buscas em períodos de sete dias, com resultados e falhas por fonte. |

## Versão 1.5.0 · Estabilidade e desempenho

O tema escuro **Órbita** mostra o total de vagas no banco, o número de vagas na lista filtrada e o total de candidaturas. O anel de cada anúncio representa a nota de aderência. Abra o cartão para conferir a justificativa.

Em **Histórico de buscas**, cada fonte mostra o tempo de coleta em segundos, o percentual de vagas novas entre as recebidas e a quantidade recebida por segundo. O tempo inclui espera por respostas e novas tentativas. Exclui a fila, os filtros centrais, a gravação e a busca posterior de links do LinkedIn. Coletores simultâneos têm tempos sobrepostos. O traço indica medida indisponível, inclusive em registros anteriores.

Uma vaga já salva ou inserida antes por outra fonte reduz o percentual de novas. Compare períodos equivalentes e confira o status. Uma consulta incompleta preserva os resultados já entregues. Em caso de HTTP 429, aguarde antes de repetir ou consulte o painel da empresa pelo link cadastrado.

A Brave começa desmarcada em cada busca. As mudanças de IA, recuperação e dashboard descritas neste guia estão no código-fonte. Os ZIPs já distribuídos não foram atualizados. Para atualizar a edição portátil, feche o Radar, faça backup da pasta de dados, extraia o ZIP 1.5.0 em uma nova pasta e execute **Abrir Radar.cmd**.

A versão **1.4.0** inclui o simulador de vagas, os filtros agrupados, o perfil por currículo, novas fontes de vagas, importação manual da B3 pelo Histórico e o manual de uso em **Sobre**. A versão em execução aparece no rodapé.

Aplicação local em Python, com SQLite. Requer Python 3.10 ou superior. A importação opcional de PDF requer `pypdf`.

No Windows, abra `Iniciar.cmd`. Ele mantém o Radar em execução no Prompt de Comando e abre o endereço correto no navegador. Se a porta 8765 estiver ocupada, o inicializador escolhe outra porta local e mostra o endereço no CMD. Mantenha o CMD aberto enquanto usa o Radar. Para encerrar, pressione Ctrl+C.

Para iniciar pelo PowerShell, use `py -3 app.py --abrir` ou `python app.py --abrir`.

As guias ficam no menu lateral esquerdo e os botões de busca permanecem no cabeçalho. Em telas estreitas, o menu vira uma faixa horizontal abaixo do cabeçalho. Os dois continuam visíveis durante a rolagem do conteúdo.

- **Parâmetros de busca** reúne o cadastro de empresas, a inclusão rápida de itens e a edição dos cargos, palavras, locais, fontes, nota mínima e demais critérios.
- **Buscar vagas** consulta os sites automáticos cadastrados, os portais integrados de Bradesco, Mercado Livre, BTG Pactual e Serasa Experian e as palavras-chave da Gupy, no período escolhido. Os resultados por fonte aparecem no Histórico.
- **Adicionar vaga por link** permite incluir anúncios de outras fontes, inclusive do LinkedIn, preenchendo título, empresa e descrição. Vagas de Especialista podem ser adicionadas manualmente como referência.
- No cartão de uma vaga, abra **LinkedIn e origem da candidatura** e cole o link do anúncio para ter um atalho adicional. Marque **Candidatei-me a partir do LinkedIn** se você se inscreveu pelo LinkedIn ou se chegou por lá e concluiu a inscrição no site da empresa. Salve para registrar a vaga em **Candidaturas**. O preenchimento é manual e fica salvo no Radar.

### Busca automática de anúncios do LinkedIn

Para ativar, configure a variável de ambiente `BRAVE_SEARCH_API_KEY` com uma chave da [Brave Search API](https://api-dashboard.search.brave.com/documentation/quickstart) e reinicie o Radar. A busca envia o cargo e a empresa da vaga ao índice público da Brave. Marque **Usar Brave nesta busca** para que o Radar tente encontrar o anúncio para as primeiras 10 vagas novas de cada execução de **Buscar vagas**. Para vagas já salvas, use **Procurar anúncio no LinkedIn** no cartão.

Quando a busca encontra uma correspondência única pelo título e pela empresa, o Radar salva **Abrir no LinkedIn** ao lado do link original. Anúncios ausentes do índice ou resultados ambíguos podem ficar sem link. Confira o status no LinkedIn e marque **Candidatei-me a partir do LinkedIn** no Radar.
- **Marcar candidatura** registra o estado localmente. O botão é reversível.
- A nota compara competências identificáveis no anúncio com as competências cadastradas. Requisitos têm peso 3 e diferenciais têm peso 1 quando as seções são reconhecidas. Formação e projetos valem metade e competências profissionais valem integralmente. Sem competências reconhecidas, a porcentagem fica pendente. Uma vaga é aderente quando atinge o limite configurado, tem pelo menos duas competências identificadas e ao menos uma delas consta no perfil profissional.
- O arquivo **vagas.sqlite3** é criado ao lado do código. Armazena vagas, marcações de candidatura e o registro de execução da busca.

## Perfil e currículo

Abra **Perfil e currículo** no menu lateral e selecione **Currículo** ou **LinkedIn** como origem. Envie um DOCX, TXT em UTF-8 ou PDF com texto selecionável de até 5 MB. Para LinkedIn, use o PDF exportado do próprio perfil. Na instalação pelo código-fonte, habilite PDFs com `python -m pip install pypdf` no Python usado para iniciar o Radar. A edição portátil 1.2.0 já inclui a biblioteca.

Após a importação, expanda as atividades para revisar os trechos identificados. Para PDFs, o Radar mostra de quantas páginas extraiu texto e identifica as páginas de origem dos trechos. Reimporte perfis anteriores que ainda exibem um único trecho por atividade. **Comparar vagas salvas** usa o período selecionado nessa seção. **Buscar vagas**, no cabeçalho, consulta as fontes no período escolhido e compara as vagas encontradas e salvas. Ambos aplicam os critérios vigentes de cargo ou termos, localização, publicação e nota mínima. Vagas salvas sem data verificável ficam fora da comparação por período.

Em cada resultado, expanda a vaga para ver a atividade em comum e os trechos da descrição e do perfil. A correspondência usa um catálogo local de expressões relacionadas por atividade. Por exemplo, “parametrização de regras” e “motor de decisão” têm uma relação potencial, que deve ser conferida pelos trechos. Se o título ou as responsabilidades indicarem trabalho contábil e o CV não apresentar evidência nessa área, ferramentas em comum como SQL ou Excel não bastam para indicar a vaga.

Enquanto houver um perfil importado, a coleta automática e a lista Aderentes também usam a comparação de atividades. Vagas já registradas continuam disponíveis para revisão e decisões manuais. O Radar guarda no SQLite a origem e os trechos reconhecidos do perfil. Use **Remover perfil** para limpar o perfil ativo e voltar à classificação por palavras-chave. Inclua o banco em backups apenas se quiser manter esses trechos.

## Análise com IA

O Radar funciona sem a NVIDIA. Para ativar a análise externa, abra **Configuração → Inteligência artificial**, escolha Nemotron 3 Ultra ou Super, cole a chave e clique em **Testar e ativar**. O teste usa uma vaga fictícia. Se a conexão falhar, a configuração anterior permanece ativa.

A chave digitada fica na memória do servidor até você desativá-la ou encerrar o processo. Fechar a aba não encerra o servidor. Se você definiu `NVIDIA_API_KEY`, o Radar volta a ler a variável na próxima inicialização. Não inclua chaves em arquivos do projeto.

### Comparar vagas salvas

1. Na mesma lista, marque de uma a quatro vagas e clique em **Analisar com IA** acima dos resultados.
2. Confira o perfil compartilhado e cada descrição. A prévia aceita até 8.000 caracteres de perfil e 16.000 por anúncio. Confira os textos encurtados e retire informações pessoais. As edições valem apenas para a consulta.
3. Autorize o envio e clique em **Enviar e analisar**. Para um lote, a NVIDIA recebe o perfil uma vez e todas as descrições na mesma chamada. A consulta pode consumir a cota da conta.
4. Confira a nota e o parecer de cada vaga antes de sair da tela. O Radar salva as notas no banco local. O parecer não fica salvo.

### Aderentes – Análise IA

O Radar dá o mesmo peso às duas avaliações. Por exemplo, 100% do Radar e 75% da NVIDIA resultam em **87,5% de média**. A NVIDIA avalia os textos revisados sem receber a nota local. A nota do Radar usa a descrição original e os critérios locais.

Em **Vagas → Aderentes – Análise IA**, aparecem as médias de **75% ou mais**, em ordem decrescente. A lista exclui vagas arquivadas e candidaturas marcadas. O corte de 75% independe da nota mínima da busca direta. Uma nova avaliação completa substitui a anterior. Uma resposta incompleta preserva o último par válido. Após mudar o perfil, analise novamente para atualizar a média.

O **asterisco (\*)** antes do cargo significa “Vaga já analisada na busca”. A avaliação pode usar apenas um trecho público. Confira o anúncio completo, a data e a disponibilidade na fonte. Uma reanálise manual completa remove o asterisco.

Se faltar uma nota, a média fica pendente. Se o lote voltar com identificadores ausentes, repetidos ou desconhecidos, confira a mensagem e tente novamente com menos vagas. Em caso de HTTP 403, confira a autorização da chave para o modelo escolhido. Em caso de HTTP 429, aguarde antes de repetir a consulta.

## Empresas e fontes

Em **Parâmetros de busca**, use **Sites de carreira** para qualquer página de vagas. Informe a empresa e o endereço, com ou sem `https://`. Para atualizar o link, salve com o mesmo nome.

- **Busca automática** identifica os painéis públicos da Gupy, Greenhouse, Ashby, Lever e Inhire e as empresas com integração. Para cadastrar uma empresa da Gupy, use o nome exibido no portal, pois a coleta pesquisa esse nome e filtra pelo painel informado.
- **Consulta manual** oferece um link para abrir a página de vagas quando o Radar não tem um coletor para aquele site.

Os links e fontes existentes aparecem na lista de sites. Quando o mesmo painel está cadastrado mais de uma vez, o Radar faz uma só consulta por painel.

### Portais externos

Na versão local, o Radar reconhece os portais abaixo. Os ZIPs portáteis gerados antes desta atualização ainda usam as integrações anteriores.

| Empresa | Fonte de vagas | O que observar |
|---|---|---|
| [Nubank](https://nu.com/pt/carreiras/localidades/brasil) | Ashby | O painel antigo da Greenhouse retornou zero anúncios. O Radar redireciona a configuração antiga para a Ashby. Os filtros de localização continuam valendo. |
| [Stone](https://jornada.stone.com.br/vagas-abertas) | Greenhouse | O Radar consulta o painel da empresa e aplica os critérios locais, independentemente dos filtros do link. |
| [Neon](https://jobs.lever.co/neon/) | Lever | O Radar usa a data de criação do anúncio. Bancos de talentos antigos podem ficar fora do período. |
| [Cielo](https://cielo.inhire.app/vagas) | Inhire | Cielo e Cielo Tec compartilham uma consulta. O Radar lê os detalhes para cargos com a senioridade selecionada. |
| [Caixa Vida e Previdência](https://caixavidaeprevidencia.gupy.io/) | Gupy | O Radar lê a página da empresa e busca a data e a descrição nos anúncios. Isso evita depender da busca pelo nome da empresa. |
| [Visa](https://visa.wd5.myworkdayjobs.com/Visa) | Workday | A consulta usa o termo “Brazil”. O portal respondeu com HTTP 429 no teste inicial, por isso a coleta ainda precisa de confirmação ao vivo. |

**Como procurar vagas em outro portal**

1. Cadastre o nome da empresa e o endereço HTTPS da página de vagas. Confira em **Minhas empresas** se aparece **Busca automática** ou **Consulta manual**.
2. Escolha o modo de recuperação no cabeçalho. A aba lembra a escolha. Novos cadastros entram na próxima busca.
3. Se quiser consultar também o índice da Brave, configure `BRAVE_SEARCH_API_KEY`, reinicie o Radar e marque **Usar Brave nesta busca**. A opção começa desmarcada. A Brave recebe termos como empresa e domínio. Essas consultas podem consumir cota.
4. Clique em **Buscar vagas**. No modo com análise de perfil, revise os dados, autorize o envio para esta busca e clique em **Buscar e analisar**.

| Modo | O que acontece |
|---|---|
| Sem recuperação extra | Usa os coletores habituais e a Brave quando marcada. |
| Recuperar links públicos | Procura anúncios estruturados e links no HTML inicial da página cadastrada. Funciona sem chave da NVIDIA. |
| Recuperar + NVIDIA (sem CV) | Envia até 24 títulos e trechos públicos para separar possíveis anúncios, páginas gerais, anúncios encerrados e casos incertos. Não calcula a aderência. |
| Analisar na busca com IA | Após a triagem, compara anúncios novos com trecho e nota local calculável. Envia o perfil revisado uma vez por lote de até quatro vagas. Médias a partir de 75% entram em **Aderentes – Análise IA** com asterisco. |

Os dois modos NVIDIA aparecem com a chave ativa. Em **Históricos → Histórico de buscas**, abra a execução e consulte **Para conferir** ou **Revisar sugestões públicas**. Para adicionar uma sugestão manualmente, abra o link original, confira e complete os dados em **Conferir e adicionar**.

A recuperação lê o HTML público sem executar JavaScript ou seguir redirecionamentos. Para integrações com falha, usa a Brave quando habilitada. Sem Brave, evita nova consulta direta após HTTP 401, 403 ou 429. Nenhum modo garante acesso a uma página bloqueada.

**Como interpretar uma busca com zero vagas**

- **Concluída com zero recebidas** indica que o coletor não retornou anúncios. Confira o portal oficial e compare o endereço com o cadastro. Uma mudança de plataforma pode deixar o painel anterior vazio.
- **Recebidas acima de zero e nenhuma nova** indica que houve anúncios para avaliar. Consulte **Motivos por vaga** e as duplicatas antes de alterar os filtros.
- **HTTP 429** indica que o portal limitou as consultas. Tente novamente mais tarde ou abra o site diretamente.

### Outros painéis integrados

A XP Inc é consultada via Greenhouse. A busca usa Eightfold para Mercado Livre, Cornerstone para Bradesco, Greenhouse para BTG Pactual e SmartRecruiters para Serasa Experian. A Serasa é consultada na listagem brasileira e usa a data de publicação do SmartRecruiters. O BTG segue a regra de primeira publicação do Greenhouse.

Natura, Santander e Visa usam o coletor Workday. Ao clicar em **Buscar vagas**, o Radar percorre a listagem de cada painel em páginas de 20 anúncios, até o limite de 100 páginas, e consulta os detalhes dos cargos com a senioridade selecionada. No modo sem recuperação extra, com a chave configurada e a opção Brave marcada, faz também uma consulta por painel no índice público e valida os links no Workday. O Histórico mostra as duas origens e reúne em **Para conferir** os anúncios compatíveis com os filtros de cargo e localização que ficaram sem data verificável. Quando o Workday informa somente o dia de publicação, o Radar compara as datas no fuso de São Paulo.

A B3 entra na busca automática com o endereço da lista **Todas as vagas**. O Radar segue a paginação, identifica cada anúncio pelo código da vaga e usa o campo **Data da publicação** na descrição. Como o portal informa apenas o dia, a comparação usa o calendário de São Paulo. Anúncios compatíveis com os filtros de cargo e localização que ficarem sem data verificável aparecem em **Para conferir**, no Histórico.

Ao lado de cada anúncio da B3 em **Para conferir**, use **Incluir como aderente** para importar título, localização, descrição e link oficial. O Radar registra sua avaliação manual e deixa a data em branco quando o portal não informa uma data verificável. Se a vaga já estiver salva, o Radar atualiza o registro e preserva a candidatura.

Alelo Brasil, Banco Pine e Livelo Brasil entram pela Inhire, com a data de primeira publicação. O Radar consulta o PicPay pelo Oracle Recruiting, e usa as listagens oficiais brasileiras da Mastercard e da MetLife. Quando a fonte informa apenas o dia, a comparação usa o calendário de São Paulo. Essas fontes participam de **Buscar vagas** e passam pelos filtros vigentes de cargo, localização, período, competências e perfil importado.

A lista de interesse prioriza empresas na interface. Para coleta automática, cadastre o link de um portal compatível em **Onde procurar → Cadastrar ou consultar sites**.

Em **Parâmetros**, informe as senioridades aceitas no título, uma por linha. Deixe a lista vazia para aceitar todos os níveis. Os termos da Gupy controlam a consulta ao portal separadamente.

Vagas que passam pelos filtros e têm lacunas no currículo ficam em **Baixa aderência ou pendente**. No **Histórico de buscas**, abra **Motivos por vaga** para consultar descartes, duplicatas e pendências das novas buscas pelo código, cargo, empresa ou motivo. O relatório cobre os anúncios entregues pelos coletores ao filtro central. Alguns portais restringem as listagens antes dessa etapa.


## Portal de Vagas da Gupy

A busca automática lê os resultados públicos do portal por termo, sem login. Ajuste os termos gerais em **Palavras-chave na Gupy**. A cobertura das buscas gerais e por empresa depende dos resultados exibidos pelo portal. A coleta usa o horário de publicação informado. Para desativar as consultas gerais, deixe o campo de termos vazio. Cadastre os painéis de empresas em **Sites de carreira**.

## Período e aderência

A primeira busca começa em 7 dias e as seguintes sugerem 24 horas. O seletor oferece 1 hora, 24 horas, 3 dias, 7 dias e 10 dias. A coleta direta aplica a nota mínima a todas as vagas, inclusive PcD. Vagas já salvas podem ser consultadas na lista Todas. Expanda o resumo para ler o texto disponível e as competências.

O Mercado Livre usa o horário de publicação informado na listagem. O Bradesco publica somente a data no formato dia/mês/ano. Para essa fonte, são aceitos os dias de calendário que a janela selecionada toca no horário de Brasília, incluindo o primeiro e o último dia. Por isso, uma janela de 24 horas pode incluir anúncios de ontem e de hoje. O SQLite guarda a data do Bradesco com a precisão fornecida pelo portal. No Windows, o coletor do Bradesco usa o `curl.exe` para validar a conexão com os certificados do sistema.

A busca direta do Mercado Livre consulta **Brasil** e **Sudeste, Brasil**. Quando a listagem informa apenas **Sudeste, Brasil**, o radar usa o local de trabalho declarado na descrição, se houver, e aplica o filtro normal. Por exemplo, **Trabalho presencial em São Paulo, capital** corresponde ao critério **São Paulo**. Se a localização continuar sendo apenas **Sudeste, Brasil**, a vaga passa pelo filtro de localização como exceção exclusiva do Mercado Livre. Cargo, período e aderência continuam valendo. O Histórico mostra os resultados das duas consultas, e vagas que aparecem em ambas entram uma única vez.

Cada cartão mostra uma explicação abaixo da nota. Para vagas aderentes, a caixa informa o mínimo atingido e as competências do perfil identificadas. Para vagas não aderentes, indica quais critérios ficaram abaixo do exigido. Uma nota pendente indica que o radar não reconheceu competências na descrição para calcular a nota.

## Histórico de buscas

A aba **Histórico** abre com as buscas de hoje e dos seis dias anteriores, no horário de Brasília. Use **Semana anterior** e **Semana seguinte** para consultar outros períodos de 7 dias. Os registros anteriores permanecem no SQLite. Cada busca registra as fontes consultadas, as consultas incompletas, os anúncios recebidos, o primeiro critério que excluiu cada anúncio, as duplicatas e as vagas novas. **Recebidas** conta os anúncios retornados pelo coletor. As contagens da Gupy são por termo de busca e podem incluir anúncios da mesma empresa em termos diferentes.

O Histórico distingue **Busca unificada** de **Busca com perfil**. A lista **Portais sem coleta direta** identifica empresas sem coletor integrado, mesmo quando a Brave encontra links para conferência. Vagas dessas empresas podem aparecer nos resultados da Gupy.

## Critérios editáveis e dashboard

Use o atalho **Adicionar item a uma lista** ou edite os quatro blocos diretamente. Clique em **Salvar alterações** para aplicar as mudanças. O resumo sinaliza possíveis repetições sem remover termos. Salve as alterações antes de cadastrar um site ou navegar para outra tela.

Em **Simular uma vaga**, cole um link salvo no Radar ou de um portal compatível (Bradesco, B3, Greenhouse, Ashby e Workday de Natura, Santander e Visa). Para os demais, selecione **Preencher manualmente**. O teste usa os valores em edição e para no primeiro filtro que excluiria o anúncio. A simulação não grava vagas, não consulta a disponibilidade em todas as fontes e não altera o histórico.

O arquivo criterios.json é criado ao lado do banco na primeira abertura. As configurações anteriores são copiadas automaticamente do SQLite. O arquivo criterios-padrao.json é a configuração inicial distribuída com o aplicativo. Guarde criterios.json e vagas.sqlite3 em backups. O dashboard cobre as vagas salvas e acompanha o filtro de pontuação selecionado. As lacunas são termos reconhecidos na descrição que ainda precisam de evidência no perfil.

## Navegação no dashboard

Após atualizar os arquivos Python, execute `Iniciar.cmd` e use a aba que ele abrir. Favoritos do navegador e o arquivo `Radar-de-Vagas.url` apontam para a porta 8765 e podem abrir uma instância anterior se ela ainda estiver em execução.

- **Total de aderentes** reúne vagas com e sem candidatura. A lista abaixo mostra as que ainda estão disponíveis. **Candidaturas na seleção** acompanha os filtros e leva às candidaturas correspondentes. **Consultas incompletas** abre a última execução do histórico.
- Use **Ver vagas** junto ao título para ir aos resultados. Marque **Já me candidatei** na própria vaga. **Desfazer** recupera a vaga sem perder os filtros.
- Abra **Publicações e competências** para comparar os resultados. Quando há uma única data de publicação, o resumo mostra as contagens daquele dia.
- A tabela coloca primeiro as vagas adicionadas pela última busca e ordena as vagas pela data de publicação mais recente. Cada vaga mostra empresa, local, nota e o principal motivo da classificação. Use **Ver detalhes** para ler a descrição e consultar competências e lacunas.
- Os filtros recolhíveis ficam ao lado dos resultados e aparecem acima deles em telas estreitas. É possível combinar empresa, competência, lacuna e faixa de nota. As barras de competências e lacunas mostram quantas vagas cada opção retornaria com os demais filtros. Clique em um filtro ativo acima da tabela para removê-lo ou use **Limpar filtros** para manter só a lista selecionada.
- O histórico agora registra quais vagas cada busca adicionou. Para uma execução anterior à atualização, o cartão mantém o total original, e a lista de vagas novas passa a funcionar na próxima busca.

## Manutenção da documentação

Sempre que uma regra da aplicação for adicionada, alterada ou removida, atualize a seção correspondente deste guia na mesma mudança. Descreva o comportamento vigente e remova orientações que deixaram de valer.

## Próximos passos propostos

1. Gravar a demonstração com dados fictícios e publicar o vídeo no LinkedIn.
2. Validar a busca de links do LinkedIn com uma chave da Brave em vagas reais. Revisar os casos de anúncios semelhantes e a cobertura do índice.
3. Preparar o repositório público com dados de exemplo, instruções de instalação a partir de uma cópia limpa e uma licença escolhida. Excluir o banco local, os critérios pessoais e as credenciais.
4. Priorizar melhorias a partir do uso, como ampliar os portais integrados e adicionar etapas ao acompanhamento de candidaturas.

## Mapa da aplicação

### Inicialização e arquitetura

```mermaid
flowchart TD
    A["Iniciar.cmd ou app.py"] --> B["Servidor local Python"]
    B --> C["Prepara o SQLite e aplica migrações"]
    C --> D["Abre o navegador se solicitado"]
    D --> E["GET com a guia e os filtros"]
    E --> F["Carrega critérios e dados da guia"]
    F --> G["Renderiza o painel"]
    G --> H["Envio de formulário"]
    H --> I["POST com validação de origem e token"]
    I --> J["Serviço executa a ação"]
    J --> K["SQLite, critérios JSON ou fonte externa"]
    J --> L["Redireciona com o resultado"]
    L --> E
```

O servidor escuta em `127.0.0.1`. O inicializador abre o navegador e pode usar outra porta local se a configurada estiver ocupada. O token dos formulários protege as ações da instância local. As telas usam os dados da mesma instalação.

### Navegação

| Guia | Fluxo e resultado |
| --- | --- |
| Dashboard | Comparar o total de aderentes com as vagas disponíveis, filtrar resultados, marcar e desfazer candidaturas. |
| Todas | Consultar todas as vagas salvas e filtrar pela faixa da nota. |
| Aderentes | Abrir as vagas que atendem aos critérios atuais e expandir a explicação da nota. |
| Aderentes – Análise IA | Consultar médias de pelo menos 75% e identificar análises feitas durante a busca. |
| Inteligência artificial | Escolher modelo, testar a conexão e desativar a chave da sessão. |
| Baixa aderência ou pendente | Revisar a classificação e o motivo da baixa aderência ou da falta de nota. |
| Candidaturas | Consultar as vagas marcadas e a origem LinkedIn quando registrada. |
| Afirmativas PcD | Ver vagas aderentes classificadas como afirmativas ou exclusivas para PcD. |
| Minhas empresas | Abrir os painéis de carreira cadastrados e as vagas aderentes das empresas de interesse. |
| Parâmetros de busca | Cadastrar empresas e fontes, acrescentar itens e editar listas e nota mínima. |
| Histórico | Navegar em períodos de sete dias e abrir uma execução para examinar fontes, exclusões, duplicatas e resultados. |

### Busca, classificação e gravação

```mermaid
flowchart TD
    A["Selecionar período e clicar em Buscar vagas"] --> E["Consultar sites automáticos e palavras-chave da Gupy em paralelo"]
    E --> F["Padronizar anúncios recebidos"]
    E -->|"Falha na fonte"| G["Registrar consulta incompleta e seguir com as demais"]
    F --> H{"Passa por cargo, termos, local e período?"}
    H -->|"Não"| I["Contar primeiro motivo de exclusão"]
    H -->|"Sim"| J{"Já visto nesta execução?"}
    J -->|"Sim"| L["Contar duplicata"]
    J -->|"Não"| M["Calcular competências, lacunas e nota"]
    M --> N{"Atende aos critérios de aderência?"}
    N -->|"Não"| I
    N -->|"Sim"| O["Gravar no SQLite por URL ou identificador"]
    O -->|"Já registrado"| L
    O -->|"Nova vaga"| P["Registrar o ID da vaga no relatório"]
    G --> Q["Consolidar relatório e concluir transação"]
    I --> Q
    L --> Q
    P --> Q
    Q --> R["Buscar links do LinkedIn se a Brave estiver configurada e marcada"]
    R --> S["Exibir resumo, resultados e histórico"]
```

- A coleta direta exige senioridade no título, correspondência com cargo ou palavra-chave, localização conforme os critérios e data dentro da janela. As regras específicas de data e localização de cada fonte estão em [Período e aderência](#período-e-aderência).
- Na coleta direta, a vaga precisa atingir a nota mínima, ter pelo menos duas competências identificáveis e incluir uma competência do perfil profissional. Requisitos, diferenciais e evidências de formação ou projetos têm pesos próprios. A nota local é recalculada com os critérios atuais ao abrir as listas. A média com IA usa as notas salvas na última análise completa.
- O relatório da execução e as vagas elegíveis são salvos na mesma transação. A busca de links do LinkedIn ocorre depois. No Histórico, o bloco de sete dias usa o horário da execução, enquanto a janela da busca usa a data de publicação dos anúncios.

### Cadastros e candidaturas

| Ação | Etapas | Resultado |
| --- | --- | --- |
| Cadastrar site de carreira | Informar nome e link. | Atalho e empresa de interesse. O Radar inclui os painéis reconhecidos na busca automática. |
| Adicionar item | Escolher categoria, informar um item, validar formato e verificar duplicata. | Item acrescentado à lista atual. |
| Editar parâmetros | Revisar listas, fontes, links e nota mínima entre 0 e 100. | Critérios atualizados para a próxima busca e para a classificação das vagas salvas. |
| Adicionar vaga por link | Informar título, empresa, endereço e descrição. A localização é opcional. | Vaga cadastrada com URL padronizada e controle de duplicatas. |
| Marcar candidatura | Marcar ou desmarcar pelo cartão. | Estado salvo no SQLite. Ao desmarcar, o Radar também limpa a indicação de origem LinkedIn. |
| Registrar origem LinkedIn | Vincular o anúncio, se disponível, e indicar que a inscrição começou pelo LinkedIn. | Atalho opcional e origem no cartão. Marcar a origem também marca a candidatura. |
| Procurar anúncio no LinkedIn | Consultar a Brave pelo cartão ou após uma busca. Com a opção marcada, a coleta tenta as primeiras dez vagas novas. | Uma correspondência única por título e empresa pode preencher o atalho. O usuário registra o status da candidatura. |

### Dados e integrações

| Componente | Responsabilidade |
| --- | --- |
| `vagas.sqlite3` | Vagas e notas em `jobs`, perfil em `settings`, relatórios em `search_history` e fontes em `brave_context`. |
| `criterios.json` | Configuração editável. Na primeira abertura, incorpora os critérios anteriores disponíveis no SQLite. |
| `criterios-padrao.json` | Configuração inicial distribuída com o código. |
| Portais de vagas | Fornecem os anúncios públicos que os coletores normalizam e encaminham para os filtros. |
| Brave Search API | Recebe termos de pesquisa como título, empresa e domínio do portal para localizar anúncios no índice público. A chave vem da variável de ambiente `BRAVE_SEARCH_API_KEY`. |
| NVIDIA NIM | Na triagem recebe títulos e trechos públicos. Na análise de aderência recebe também o perfil revisado e autorizado. |

## Guia de versionamento

### Histórico conhecido

| Marco | Entregas |
| --- | --- |
| Base do Radar, sem número confirmado | Aplicação local em Python e SQLite, busca em fontes de vagas, aderência por competências, listas, dashboard e histórico por execução. |
| Evolução da base, sem tags confirmadas | Portais diretos e atalhos; cadastros de empresas e parâmetros; candidaturas e origem LinkedIn; busca opcional via Brave; inicializador com abertura no navegador e porta alternativa; navegação fixa. |
| **1.1.0** | Nome e logotipo Radar de Carreira, versão no rodapé e histórico em blocos de sete dias. |
| **1.4.0** | Parâmetros em quatro blocos, avisos de duplicidade e simulação por link ou texto. |
| **1.3.0** | Senioridade configurável, revisão de lacunas e motivos por vaga. |
| **1.2.0** | Importação de currículo ou PDF do LinkedIn, comparação por atividades, novas fontes, inclusão manual de anúncios da B3 e manual em Sobre. |
| **2.0.0**, planejada | Login, dados por usuário, revisão das habilidades extraídas e sugestões de carreira com análise semântica. |

Os marcos anteriores a **1.1.0** descrevem a evolução conhecida. Datas e números de lançamento dependem de registros verificáveis.

### Como versionar e publicar

| Componente | Quando avançar | Exemplo |
| --- | --- | --- |
| Correção | Ajuste compatível ou correção de erro. | `1.1.0` → `1.1.1` |
| Funcionalidade | Recurso novo compatível com a instalação e os dados existentes. | `1.1.1` → `1.2.0` |
| Versão principal | Mudança incompatível ou migração coordenada de acesso e dados. | `1.2.0` → `2.0.0` |

1. Escolha o número conforme o impacto e atualize `APP_VERSION` em `radar/config.py`, que alimenta o rodapé.
2. Registre as mudanças, instruções de atualização e limitações conhecidas nas notas da versão.
3. Valide a instalação limpa e a atualização com cópias do banco e dos critérios. Confira busca, parâmetros, candidaturas e histórico.
4. Revise o conteúdo público para excluir o banco local, os critérios pessoais e as credenciais. Depois da validação, marque o commit com uma tag como `v1.1.0` e publique as notas da versão.

## Plano da versão 2.0

A página de entrada terá um resumo do Radar, uma ilustração fictícia de fundo e um formulário com login, senha e as ações **Entrar** e **Criar conta**. A tela seguirá o tema Órbita. Os dados pessoais só aparecerão após a autenticação.

Cada pessoa terá acesso ao próprio perfil e às próprias candidaturas. A importação local de currículo e de PDF do LinkedIn já existe na versão 1.2.0. A próxima etapa prevê revisão de habilidades, comparação semântica e sugestões de carreira com evidências.

```mermaid
flowchart LR
    A["Criar conta ou entrar"] --> B["Abrir perfil pessoal"]
    B --> C["Importar currículo ou dados do LinkedIn"]
    C --> D["Extrair habilidades com evidências"]
    D --> E["Revisar, corrigir e confirmar"]
    E --> F["Salvar habilidades no perfil"]
    F --> G["Sugerir cargos, áreas e próximos passos"]
    G --> H["Aplicar sugestões aos critérios de busca"]
```

| Ordem | Entrega planejada | Condição de aceite |
| --- | --- | --- |
| 1 | Login e dados por usuário | Cada pessoa acessa apenas seus critérios, perfil, vagas salvas, candidaturas e histórico. Os dados locais podem ser migrados para a conta escolhida. |
| 2 | Revisão de habilidades importadas | O usuário pode corrigir ou remover habilidades sugeridas a partir do currículo ou PDF do LinkedIn antes de confirmar. |
| 3 | Análise semântica | O Radar compara trechos do currículo e da vaga mesmo quando usam vocabulários diferentes e apresenta as evidências da associação. |
| 4 | Cadastro automático de habilidades | O Radar propõe habilidades, indica de onde vieram, reúne duplicatas e salva os itens confirmados no perfil. |
| 5 | Sugestões de carreira | O Radar sugere cargos ou áreas com base nas habilidades confirmadas, explica a relação, aponta lacunas e permite incorporar a sugestão à busca. |

Antes da implementação, definir o modelo de autenticação, a migração da instalação local e as regras para retenção, exportação e exclusão dos dados do perfil.

## Arquitetura

| Arquivo | Responsabilidade |
| --- | --- |
| `app.py` | Ponto de entrada usado pelo terminal e pelo `Iniciar.cmd`. |
| `radar/web.py` | Servidor HTTP local, validação dos formulários e encaminhamento das requisições. |
| `radar/views.py` e `layout.html` | Listas de vagas, filtros, formulários, dashboard e estilos. |
| `radar/service.py` | Operações dos formulários de busca, critérios, candidatura e cadastro manual. |
| `radar/discovery.py` | Busca em paralelo, janela de publicação, filtros e gravação de vagas elegíveis. |
| `radar/providers.py` | Leitura dos anúncios públicos de Greenhouse, Ashby, Lever e Gupy. |
| `radar/career_portals.py` | Coleta dos painéis Cornerstone, Eightfold e SmartRecruiters e configuração dos portais diretos. |
| `radar/linkedin.py` | Localização de anúncios no índice público da Brave e associação de links às vagas. |
| `radar/nvidia.py` | Conexão, triagem pública, análise individual e em lote. |
| `radar/recovery.py` | Leitura de páginas públicas e extração de links e anúncios estruturados. |
| `radar/matching.py` | Aderência, evidência profissional e classificação PcD. |
| `radar/identity.py` e `radar/text.py` | Padronização de URLs e datas, comparação de termos e conversão de HTML em texto. |
| `radar/database.py` e `radar/criteria.py` | Acesso ao SQLite e leitura, validação e gravação dos critérios. |
| `radar/config.py` | Caminhos, porta e parâmetros compartilhados. |

Na busca, o servidor recebe o formulário, o serviço carrega os critérios e a coleta consulta os provedores. Cada provedor devolve o link, identificador, cargo, empresa, localização, publicação e descrição. A coleta filtra os anúncios e grava os aprovados no SQLite, que evita duplicatas por URL ou identificador da fonte. Ao abrir o painel, a interface recalcula a nota das vagas salvas com os critérios vigentes.

Para ajustar um portal direto, procure por `coletar_mercado_livre`, `coletar_bradesco` ou `coletar_smartrecruiters` em `radar/career_portals.py`. A função `buscar_vagas`, em `radar/discovery.py`, aplica os filtros e registra o resultado de cada fonte. Para revisar o cálculo da nota, comece por `calcular_aderencia`, em `radar/matching.py`.

## Configuração e atualização

- `RADAR_PORT` define a porta HTTP. O padrão é `8765`, com acesso local pelo endereço `127.0.0.1`.
- `RADAR_DB` define o caminho do SQLite. A pasta precisa existir e também recebe o `criterios.json`.
- Para atualizar uma instalação, feche o radar, faça backup de `vagas.sqlite3` e `criterios.json` e mantenha esses dois arquivos junto à nova versão. Distribua `app.py`, a pasta `radar/`, `layout.html`, `criterios-padrao.json` e `Iniciar.cmd` para permitir a inicialização no Windows.
- Se uma fonte aparecer como **Consulta incompleta**, confira o identificador configurado ou tente buscar novamente. A coleta pode salvar vagas de outras fontes na mesma execução.
