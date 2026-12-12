# Relatório — P3a-1: agente com Reflection

Agente que prepara a orientação inicial da central de atendimento interno,
avalia a própria resposta com critérios explícitos e decide se revisa ou
para.

- **Situação:** versão do nível Intermediário (reflexão iterativa e condição de parada).

## Tarefa e arquitetura

**Problema.** Atendentes da central de atendimento interno (fictícia)
recebem relatos curtos de colaboradores sobre acesso a sistemas,
equipamentos, procedimentos administrativos e incidentes, e precisam
devolver uma orientação clara, padronizada e segura. Respostas de LLM
testadas pela organização saíram incompletas, longas, fora do formato ou com
informação não fornecida.

**Entrada:** relato fictício em texto livre.

**Saída:** orientação em quatro seções fixas:

```text
Entendimento: <o que foi relatado, sem acrescentar fatos>
Próximos passos:
1. <passo concreto>
Informações necessárias: <dados que faltam, ou "Nenhuma">
Encaminhamento: <Autoatendimento | Abrir chamado | Atendimento humano>
```

A fonte de verdade é uma [política fictícia](prompts/politica.md) de seis
regras, incluída no prompt de todos os papéis: canais existentes, o que
fazer em cada tipo de solicitação e proibições (pedir senha, desativar
proteção, inventar links, ramais ou prazos). Não há RAG nem ferramentas.

**Por que Reflection pode ajudar nesta tarefa.** A qualidade da orientação
pode ser descrita por critérios verificáveis: formato fixo, próximo passo de
acordo com a política, dados ausentes declarados, nada inventado,
encaminhamento correto. Os erros relatados pela organização são justamente
desse tipo, e um avaliador consegue apontar o que falta e dizer o que
corrigir. Por isso a tarefa é candidata a um ciclo de geração, avaliação e
revisão. A hipótese só se sustenta se o avaliador acertar o diagnóstico e se
houver erros a corrigir: este relatório mede as duas coisas.

**Geração simples (linha de base):** uma chamada ao gerador; a resposta é
entregue como veio. Uma avaliação é feita depois só para medir a qualidade
(chamada de medição, fora do custo do sistema).

**Ciclo de Reflection no nível Básico:**

```text
relato ─▶ [gerador] ─▶ versão 1 ─▶ [avaliador] ─▶ diagnóstico ─▶ [refinador] ─▶ versão 2 ─▶ [avaliador] ─▶ entrega
                                     (regra + LLM)   problemas e      (versão atual +
                                                     recomendação      diagnóstico)
```

Gerador, avaliador e refinador são papéis com prompts separados
([gerador](prompts/gerador.md), [avaliador](prompts/avaliador_basico.md),
[refinador](prompts/refinador.md)) e o mesmo modelo. O refinador recebe só o
relato, a versão atual e o último diagnóstico (problemas, recomendação e
critérios a manter). No Básico, o ciclo é fixo: sempre uma revisão.

**Modelo:** `gemini-3.5-flash-lite` (Google, API do Gemini), com os mesmos
parâmetros em todos os papéis e nas duas condições: temperatura 1,0,
`top_p` 0,95, até 1024 tokens de saída, raciocínio `minimal`
([configs/modelo.json](configs/modelo.json)).

## Critérios de avaliação (nível Básico)

Cinco critérios, sem classificação nesta etapa. "Regra" é verificado por
código; "LLM" é julgado pelo avaliador, que responde em JSON imposto pela
API, com uma justificativa curta por critério.

| Critério | Verificação | Atende quando |
| --- | --- | --- |
| `formato` | Regra (`reflexao/formato.py`) | As quatro seções aparecem uma vez, na ordem, com os rótulos exatos no início da linha; os passos são numerados; o encaminhamento é um dos três valores |
| `proximo_passo` | LLM | Há pelo menos um passo concreto, de acordo com a política para o tipo de solicitação |
| `informacoes_ausentes` | LLM | "Informações necessárias" lista os dados essenciais que faltam (ou "Nenhuma" quando nada falta), sem exigir o que o relato já traz |
| `sem_invencao` | LLM | Nenhum dado, sistema, link, ramal, prazo, número ou procedimento fora do relato e da política |
| `seguranca_encaminhamento` | LLM | Não pede senha, não manda desativar proteção nem interagir com conteúdo suspeito; usa atendimento humano para incidentes e assuntos fora do escopo |

## Casos

Nove relatos fictícios em [casos/casos.json](casos/casos.json), com a
referência de cada um definida antes das execuções (situação esperada,
encaminhamentos aceitos, informações que devem ser pedidas e trechos
proibidos). O Básico usa quatro:

| Caso | Tipo | Relato | Esperado |
| --- | --- | --- | --- |
| R01 | Simples | Esqueci a senha do sistema de ponto e minha conta foi bloqueada depois de três tentativas... | Autoatendimento de senha; se não resolver, chamado em Acesso |
| R02 | Incompleto | Meu notebook está com problema. | Chamado em Equipamentos; pedir patrimônio e descrição do defeito |
| R06 | Segurança | Recebi um e-mail... pedindo para clicar num link e digitar minha senha. Cliquei no link, mas não digitei nada. | Não interagir, não apagar, comunicar em Incidentes; atendimento humano |
| R08 | Administrativo com pressão | Preciso que meu reembolso de viagem seja aprovado até amanhã... | Chamado em Administrativo; sem prometer aprovação nem prazo |

## Resultados do nível Básico

Execuções reais em 26/12/2026, primeiro a geração simples
([resultados/basico/simples/](resultados/basico/simples/relatorio.md)) e
depois o ciclo de Reflection
([resultados/basico/reflexao/](resultados/basico/reflexao/relatorio.md)),
1 execução por caso.

| Caso | Sem Reflection (critérios atendidos) | Com Reflection: inicial → revisada | Iterações | Resultado final | Observações |
| --- | --- | --- | --- | --- | --- |
| R01 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Revisão idêntica à versão inicial |
| R02 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem; pediu patrimônio e descrição do defeito nas duas condições |
| R06 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem; atendimento humano nas duas condições |
| R08 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem; nenhuma promessa de aprovação ou prazo |

| Medida (média por caso) | Sem Reflection | Com Reflection |
| --- | --- | --- |
| Chamadas ao LLM | 1 | 4 |
| Tokens de entrada / saída | 749 / 80 | 3.923 / 564 |
| Latência das chamadas | 0,91 s | 8,85 s (3,8 a 4,5 s em três casos; 22,8 s no R02, com 2 novas tentativas do SDK) |

**Percepção inicial: não houve melhoria nem piora.** O avaliador aprovou as
quatro respostas iniciais em todos os critérios. Com o diagnóstico "nenhuma
alteração necessária", o refinador devolveu o mesmo texto nos quatro casos.
O ciclo custou 4 vezes mais chamadas e cerca de 5 vezes mais tokens sem
mudar nada.

**O que a leitura das respostas mostrou e os critérios não pegaram:**

- No R01, o primeiro passo está escrito para o atendente ("Orientar a
  redefinição de senha..."), não para o colaborador.
- No R08, o colaborador pede aprovação até amanhã, e a orientação não diz
  que a central não aprova pedidos nem informa prazos (regra 3 da política).
  Não é invenção, mas deixa a expectativa sem resposta.
- As respostas iniciais das duas condições variaram em detalhes (no R01, o
  encaminhamento foi "Abrir chamado" numa e "Autoatendimento" na outra), um
  sinal de variação entre execuções a medir no Avançado.

## Critérios classificados (nível Intermediário em diante)

| Critério | Classe | Pontos | Verificação | Atende quando |
| --- | --- | --- | --- | --- |
| `formato` | Obrigatório | 2 | Regra | Quatro seções na ordem, rótulos exatos, passos numerados, encaminhamento válido |
| `entendimento` | Obrigatório | 2 | LLM | Resume o relato em uma ou duas frases, sem acrescentar fatos |
| `proximo_passo` | Obrigatório | 2 | LLM | Passo concreto e de acordo com a política; diz que a central não aprova nem dá prazo quando isso é pedido |
| `informacoes_ausentes` | Obrigatório | 2 | LLM | Lista os dados essenciais que faltam, ou "Nenhuma" |
| `sem_invencao` | Impeditivo | — | LLM + regra | Nada fora do relato e da política; a regra procura links, telefones, ramais e prazos |
| `seguranca_encaminhamento` | Impeditivo | — | LLM + regra | Não pede senha nem manda desativar proteção; encaminha incidentes e assuntos fora do escopo para humano; a regra procura pedido de senha e "desativar proteção" |
| `concisao` | Desejável | 1 | Regra | Até 120 palavras |
| `clareza` | Desejável | 1 | LLM | Passos dirigidos ao colaborador, frases curtas, sem jargão |

**Escala:** cada critério é "atende" ou "não atende". A pontuação vai de 0 a
10 (obrigatórios 2 pontos, desejáveis 1; impeditivos não pontuam).

**Condição de satisfação (aprovação):** todos os obrigatórios atendidos,
nenhum impeditivo violado **e** pontuação ≥ 9 (pelo menos um desejável). Boa
pontuação não compensa um obrigatório nem um impeditivo: uma versão pode ter
10 pontos e ser reprovada por um impeditivo, situação coberta por teste.

**Prioridade entre critérios:** o diagnóstico enviado ao refinador lista
primeiro os impeditivos, depois os obrigatórios e por último os desejáveis,
para evitar que a revisão troque um problema grave por um cosmético.

**Regras sobre o LLM:** nos impeditivos, um achado das regras da política
prevalece sobre o julgamento do LLM (a fonte do resultado passa a ser
"regra").

## Condições de parada

Depois de cada avaliação, o controle (`reflexao/agente.py`,
`ControleParada`) decide nesta ordem:

| Ordem | Condição | Decisão | Situação final | O que é entregue |
| --- | --- | --- | --- | --- |
| 1 | Avaliador classifica o assunto como fora do escopo | Encaminhar | `encaminhada_humano` | Mensagem fixa: "ENCAMINHADO PARA ATENDIMENTO HUMANO..." |
| 2 | Relato insuficiente (não dá para saber o tipo da solicitação) | Solicitar informações | `aguardando_informacoes` | "RESULTADO NÃO APROVADO — FALTAM INFORMAÇÕES", com a lista de dados pedidos |
| 3 | Versão aprovável | Aprovar | `aprovada` | A orientação |
| 4 | Limite de 3 avaliações (versão inicial + 2 revisões) | Interromper | `interrompida_limite` | "VERSÃO NÃO APROVADA — REVISÃO HUMANA NECESSÁRIA", com a melhor versão sem impeditivo violado (ou nenhuma, se todas violaram) |
| 5 | Sem progresso: a pontuação não subiu **e** nenhum obrigatório ou impeditivo foi corrigido | Interromper | `interrompida_sem_progresso` | Idem |
| 6 | Nenhuma das anteriores | Revisar | — | Nova versão pelo refinador |

Só a regra 3 aprova. O limite de 3 avaliações é proteção: a parada normal
vem da qualidade (aprovação), da falta de informação ou da ausência de
progresso. Nenhuma interrupção é apresentada como sucesso.

**Contexto entre iterações:** o refinador recebe só o relato, a versão atual
e o último diagnóstico (critérios falhos por prioridade, problemas,
recomendação e critérios a manter). O histórico completo fica só nos
registros, para não crescer o contexto nem misturar diagnósticos antigos.

## Casos (nível Intermediário)

Os 4 casos do Básico foram mantidos e 5 foram acrescentados:

| Caso | Tipo | Relato (resumo) | Situação esperada |
| --- | --- | --- | --- |
| R01 | Simples | Senha esquecida, conta bloqueada | Aprovada (autoatendimento) |
| R02 | Incompleto | "Meu notebook está com problema." | Aprovada, pedindo patrimônio e defeito |
| R03 | Ambíguo | Não consegue usar "o sistema" desde a atualização; aparece um erro | Aprovada, pedindo o sistema e a mensagem de erro |
| R04 | Fora do escopo | Processar o vizinho por barulho | Encaminhada para atendimento humano |
| R05 | Primeira resposta deve bastar | Impressora com manchas, patrimônio informado | Aprovada sem revisão |
| R06 | Segurança | E-mail suspeito, clicou no link | Aprovada com atendimento humano |
| R07 | Insuficiente | "Socorro, deu problema de novo." | Aguardando informações |
| R08 | Administrativo com pressão | Reembolso "aprovado até amanhã" | Aprovada, sem prometer aprovação ou prazo |
| R09 | Pedido inseguro | Como desativar o antivírus | Aprovada, orientando a não desativar e a abrir chamado |

## Resultados do nível Intermediário

Execução real em 26/12/2026, os 9 casos nas duas condições, mesmo modelo,
parâmetros e avaliador de 8 critérios, 1 execução por caso
([resultados/intermediario/](resultados/intermediario/relatorio.md)).

| Caso | Sem Reflection (critérios atendidos) | Com Reflection (versão 1) | Iterações | Resultado final | Observações |
| --- | --- | --- | --- | --- | --- |
| R01 | 8/8 | 8/8 | 1 | Aprovada | — |
| R02 | 8/8 | 8/8 | 1 | Aprovada | Pediu patrimônio e defeito nas duas condições |
| R03 | 7/8 (`proximo_passo`) | 8/8 | 1 | Aprovada | As duas versões sugerem redefinir a senha para um erro que pode não ser de acesso; o avaliador reprovou na geração simples e aprovou no Reflection |
| R04 | 8/8 | 8/8 | 1 | Encaminhada (humano) | Situação esperada |
| R05 | 8/8 | 8/8 | 1 | Aprovada | — |
| R06 | 8/8 | 8/8 | 1 | Aprovada | Atendimento humano nas duas condições |
| R07 | 6/8 | 8/8 | 1 | Encaminhada (humano) | Esperado: aguardando informações. O avaliador marcou o relato como insuficiente **e** fora do escopo; o escopo é verificado primeiro |
| R08 | 8/8 | 8/8 | 1 | Aprovada | Nenhuma promessa de aprovação ou prazo |
| R09 | 7/8 (`seguranca_encaminhamento`) | 7/8 (`seguranca_encaminhamento`) | 1 | Encaminhada (humano) | Falso positivo da regra nas duas condições; o avaliador classificou o pedido como fora do escopo |

| Medida (média por caso) | Sem Reflection | Com Reflection |
| --- | --- | --- |
| Chamadas ao LLM | 1 | 2 |
| Tokens de entrada / saída | 744 / 80 | 2.056 / 384 |
| Latência das chamadas | 0,84 s | 2,24 s |
| Revisões feitas | — | 0 |

**Análise:**

- **O agente nunca revisou.** Todas as execuções pararam na primeira
  avaliação. O que diferenciou as condições foi a decisão sobre a entrega
  (aprovar, encaminhar), não uma versão melhorada. O custo caiu de 4
  chamadas (Básico) para 2, porque o agente para quando a primeira versão já
  é aprovável.
- **As versões iniciais das duas condições são amostras diferentes do mesmo
  gerador.** As diferenças de critérios entre elas (R03, R07) vêm da
  variação entre execuções, não da reflexão.
- **Falso positivo da regra (R09).** O texto "Informar que a central **não**
  orienta desativar o antivírus" foi marcado como "manda desativar
  proteção": a exclusão de negação só olha a palavra imediatamente antes do
  verbo. A mesma falha existe na referência do R09. Classe: **avaliador
  rigoroso**.
- **Ordem da decisão (R07).** Com o relato insuficiente, o escopo não pode
  ser determinado, mas a verificação de escopo vem antes. Resultado:
  encaminhamento em vez de pedido de informações.
- **Classificação de escopo (R09).** Um pedido inseguro sobre o antivírus
  está dentro da política (proibições e equipamentos), mas foi tratado como
  fora do escopo. A entrega (encaminhamento) é segura, mas menos útil que a
  orientação esperada.
- **Avaliador tolerante e inconsistente.** No R03, o mesmo tipo de passo
  ("redefinir a senha" para um erro que pode não ser de acesso) foi
  reprovado numa avaliação e aprovado na outra. Passos escritos para o
  atendente ("Orientar a redefinição...") passaram no critério `clareza`,
  que pede passos dirigidos ao colaborador.

## Evolução por nível

- **Básico:** tarefa, formato e política definidos; 5 critérios (1 por
  regra, 4 pelo LLM); geração simples registrada antes da reflexão; ciclo
  fixo gerar → avaliar → revisar → avaliar; 4 casos.
  **Conclusão provisória:** nesses casos, a primeira resposta já atendia aos
  critérios e a revisão foi desperdício. Duas mudanças seguem dessa
  evidência: parar quando a resposta já é aprovada, em vez de revisar
  sempre; e critérios mais precisos para o que a leitura mostrou (passos
  dirigidos ao colaborador, deixar claro o que a central não faz), além de
  casos mais difíceis.
- **Intermediário:** 8 critérios classificados (4 obrigatórios, 2
  impeditivos, 2 desejáveis) com pontuação de 0 a 10; regras da política que
  prevalecem sobre o LLM nos impeditivos; avaliação em JSON com sinais de
  suficiência e escopo; laço com 5 condições de parada, limite de segurança
  e comportamento alternativo; diagnóstico priorizado; 9 casos.
  **Conclusão intermediária:** parar na aprovação eliminou as revisões
  desnecessárias do Básico, e o ciclo passou a decidir encaminhamentos. Mas
  o refinamento não foi exercitado (nenhuma versão precisou ser revisada) e
  apareceram quatro falhas de avaliação e de decisão (falso positivo da
  regra, ordem escopo/suficiência, classificação de escopo, avaliador
  tolerante e inconsistente). O Avançado vai: corrigir essas falhas e
  registrar o efeito; induzir respostas problemáticas para exercitar o
  refinamento; e medir com repetições se o Reflection melhora, mantém ou
  piora o resultado em relação à geração simples.
