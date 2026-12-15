# Radar de Carreira

O Radar de Carreira reúne vagas de diferentes portais, compara os requisitos dos anúncios com o seu perfil e ajuda você a decidir onde se candidatar. A aplicação roda no seu computador e abre no navegador.

Este guia acompanha o código-fonte. Os ZIPs portáteis já gerados podem não incluir os recursos mais recentes.

## Como funciona

1. **Defina o que procura.** Escolha cargos, senioridade, locais e competências. Se quiser, importe seu currículo ou o PDF do seu perfil do LinkedIn.
2. **Busque vagas em vários portais.** O Radar consulta fontes como Gupy, Greenhouse e Ashby, aplica seus filtros e evita salvar anúncios repetidos.
3. **Entenda a nota de aderência.** Veja quais competências do anúncio correspondem ao seu perfil, quais faltam e quais trechos do currículo ajudam a avaliar a vaga.
4. **Acompanhe as candidaturas.** Marque as vagas para as quais se candidatou e consulte o painel para comparar resultados. O histórico mostra quantas vagas cada fonte trouxe e por que alguns anúncios ficaram de fora.

No Dashboard, **Total de aderentes** inclui vagas com e sem candidatura. Use **Já me candidatei** na própria vaga e **Desfazer** para corrigir uma marcação sem perder os filtros.

## Dados e privacidade

O Radar calcula a nota de competências localmente e guarda o perfil, as vagas e o histórico em um banco SQLite no seu computador. A busca de anúncios requer internet. A integração opcional com a Brave permite procurar anúncios em portais sem coleta direta, localizar links do LinkedIn e consultar informações públicas sobre uma vaga sem enviar o currículo.

## Análise opcional com NVIDIA NIM

Em **Configuração → Inteligência artificial**, escolha o modelo, cole a chave e use **Testar e ativar**. O teste envia apenas um exemplo fictício. A chave digitada fica na memória do processo local até desativá-la ou encerrar o servidor. Fechar a aba não encerra o servidor. Se definida, a variável de ambiente `NVIDIA_API_KEY` é lida novamente a cada inicialização.

Marque de uma a quatro vagas na mesma lista e clique em **Analisar com IA** na barra acima dos resultados. Confira as descrições e o perfil compartilhado. Em lote, o Radar envia o perfil uma única vez na mesma chamada que as descrições. Cada vaga recebe um parecer e uma média próprios. Remova informações pessoais antes de autorizar. **Enviar e analisar** transmite os textos revisados à NVIDIA com instruções para gerar o parecer. A consulta pode consumir a cota da conta. O Radar não grava o parecer no banco e mantém a nota local inalterada.

### Aderentes – Análise IA

Em **Vagas → Aderentes – Análise IA**, o Radar mostra as oportunidades disponíveis com média de pelo menos 75%, da maior para a menor. A média usa pesos iguais para a nota local e a da NVIDIA. O banco local registra só as duas notas da última análise completa por vaga. Uma nova média abaixo de 75% retira a vaga da lista. Uma análise incompleta preserva o resultado anterior.

Vagas arquivadas ou com candidatura marcada ficam fora da lista. Mudanças no perfil não recalculam a média salva. Para atualizar as notas ou incluir uma análise anterior à criação da lista, analise a vaga novamente.

### Recuperação de novos portais

Cadastre uma página HTTPS em Parâmetros de busca. O Radar considera o cadastro atualizado a cada busca e lembra o modo de recuperação na aba. A opção **Recuperar links públicos** lê a página de portais sem integração e procura links do mesmo domínio e anúncios JobPosting no HTML inicial. Não executa JavaScript, não segue redirecionamentos e não exige Brave.

Para integrações com falha, a recuperação usa o índice da Brave quando habilitado. Sem Brave, tenta a página cadastrada, exceto após HTTP 401, 403 ou 429. Sem uma fonte pública acessível, a busca pode ficar sem sugestões.

Com a chave NVIDIA ativa, **Recuperar + NVIDIA (sem CV)** envia até 24 títulos e trechos públicos por busca para triagem, sem currículo. Pode consumir cota. A classificação não confirma validade, data ou aderência. Confira as sugestões no histórico de buscas.

Para comparar vagas recuperadas com o perfil, selecione **Analisar na busca com IA** e revise o texto antes de autorizar cada busca. Após a triagem, anúncios novos com trecho e nota local calculável são comparados em lotes de até quatro, com um envio do perfil por lote. O Radar inclui os que atingirem média de 75% em **Vagas → Aderentes – Análise IA**. O asterisco identifica a análise feita durante a busca. Confira a descrição completa, a data e a disponibilidade na fonte antes de se candidatar.

Consulte o [manual de análise com IA](LEIA-ME.md#análise-com-ia) para entender os limites dos textos, a média pendente e a reanálise.

## Como iniciar

Com **Python 3.10 ou superior** instalado, abra `Iniciar.cmd` no Windows ou execute o comando abaixo na pasta do projeto.

```bash
python app.py --abrir
```

Para importar PDFs, instale a biblioteca opcional com `python -m pip install pypdf`.

Veja [como consultar portais externos e interpretar buscas sem resultados](LEIA-ME.md#portais-externos). A coleta direta funciona sem chaves da Brave ou da NVIDIA.

[Manual de uso](LEIA-ME.md) · [Mapa do código e guia de manutenção](LEIA-ME_MAPS.md)
