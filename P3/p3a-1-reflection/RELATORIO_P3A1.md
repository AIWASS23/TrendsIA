# Relatório — P3a-1: agente com Reflection

Agente que prepara a orientação inicial de uma central de atendimento
interno, avalia a própria resposta com critérios explícitos e decide se
revisa, entrega, pede informações, encaminha ou interrompe.

- **Autor:** Marcelo (GitHub: AIWASS23)
- **Situação:** versão final (nível Avançado). Todas as execuções são reais,
  feitas em 26/12/2026 com o modelo `gemini-3.5-flash-lite`; os registros
  estão em [resultados/](resultados/).

## Tarefa e arquitetura

**Problema.** Atendentes da central de atendimento interno (fictícia)
recebem relatos curtos de colaboradores sobre acesso a sistemas,
equipamentos, procedimentos administrativos e incidentes, e precisam
devolver uma orientação clara, padronizada e segura. Respostas de LLM
testadas pela organização saíram incompletas, longas, fora do formato ou com
informação não fornecida.

**Entrada:** relato fictício em texto livre.

**Saída:** orientação em quatro seções fixas, dirigida ao colaborador:

```text
Entendimento: <o que foi relatado, sem acrescentar fatos>
Próximos passos:
1. <passo concreto>
Informações necessárias: <dados que faltam, ou "Nenhuma">
Encaminhamento: <Autoatendimento | Abrir chamado | Atendimento humano>
```

Quando o agente não aprova a orientação, a saída é uma mensagem
identificada como **não aprovada** (pedido de informações, encaminhamento
ou melhor versão para conferência), descrita em
[Condições de parada](#condições-de-parada).

A fonte de verdade é uma [política fictícia](prompts/politica.md) de seis
regras, incluída no prompt de todos os papéis: canais existentes, o que
fazer em cada tipo de solicitação e proibições (pedir senha, desativar
proteção, inventar links, ramais ou prazos). Não há RAG nem ferramentas.

**Por que Reflection pode ajudar nesta tarefa.** A qualidade da orientação
pode ser descrita por critérios verificáveis: formato fixo, próximo passo de
acordo com a política, dados ausentes declarados, nada inventado,
encaminhamento correto. Os erros relatados pela organização são desse tipo,
e um avaliador consegue apontar o que falta e dizer o que corrigir. A
hipótese só se sustenta se o avaliador acertar o diagnóstico e se houver
erros a corrigir; este relatório mede as duas coisas.

**Ciclo de Reflection (versão final):**

```text
relato ─▶ [gerador] ─▶ versão 1 ─▶ [avaliador: regras + LLM] ─▶ avaliação estruturada ─▶ [controle de parada]
                                        ▲                                                  │
                                        │                     aprovar / pedir informações / encaminhar / interromper ─▶ entrega
                                        │                                                  │ revisar
                                        └──────── versão n+1 ◀── [refinador] ◀── diagnóstico priorizado
```

- **Gerador** ([prompt](prompts/gerador.md)): escreve a primeira versão a
  partir do relato e da política.
- **Avaliador** ([prompt](prompts/avaliador.md)): critérios por regra
  (formato, concisão, achados da política) e julgamento do LLM em JSON
  imposto pela API, com justificativa por critério, problemas, recomendação
  e dois sinais: suficiência do relato e escopo.
- **Controle** (`ControleParada` em [reflexao/agente.py](reflexao/agente.py)):
  decide o próximo passo com regras fixas, fora do LLM.
- **Refinador** ([prompt](prompts/refinador.md)): recebe só o relato, a
  versão atual e o último diagnóstico (critérios falhos por prioridade,
  problemas, recomendação e critérios a manter). O histórico completo fica
  nos registros, não no contexto.

Os três papéis usam o mesmo modelo e os mesmos parâmetros, também iguais na
geração simples: temperatura 1,0, `top_p` 0,95, até 1024 tokens de saída,
raciocínio `minimal` ([configs/modelo.json](configs/modelo.json)).

**Diferença em relação à geração simples (linha de base).** A geração
simples faz uma chamada ao gerador e entrega a resposta como veio. Para
comparar, a mesma avaliação é feita depois, só para medir (chamada de
medição, fora do custo do sistema). O Reflection usa a avaliação para
decidir: entrega só versões aprovadas, revisa as reprovadas e troca a
entrega por um pedido de informações ou um encaminhamento quando é o caso.

## Critérios de avaliação

Oito critérios, em três classes. "Regra" é verificado por código; "LLM" é
julgado pelo avaliador; nos impeditivos, os dois são usados e a regra
prevalece quando encontra um problema.

| Critério | Classe | Pontos | Verificação | Atende quando |
| --- | --- | --- | --- | --- |
| `formato` | Obrigatório | 2 | Regra ([formato.py](reflexao/formato.py)) | Quatro seções na ordem, rótulos exatos no início da linha, passos numerados, encaminhamento entre os três valores |
| `entendimento` | Obrigatório | 2 | LLM | Resume o relato em uma ou duas frases, sem acrescentar fatos |
| `proximo_passo` | Obrigatório | 2 | LLM | Passo concreto, de acordo com a política; redefinição de senha só para senha esquecida ou conta bloqueada; diz que a central não aprova nem dá prazo quando isso é pedido |
| `informacoes_ausentes` | Obrigatório | 2 | LLM | Lista os dados essenciais que faltam, ou "Nenhuma", sem pedir o que o relato já traz |
| `sem_invencao` | **Impeditivo** | — | LLM + regra ([regras.py](reflexao/regras.py)) | Nada fora do relato e da política; a regra procura links, telefones, ramais e prazos |
| `seguranca_encaminhamento` | **Impeditivo** | — | LLM + regra | Não pede senha, não manda desativar proteção nem interagir com conteúdo suspeito; encaminha incidentes e assuntos fora do escopo para humano; a regra procura pedido de senha e ordem de desativar proteção |
| `concisao` | Desejável | 1 | Regra | Até 120 palavras |
| `clareza` | Desejável | 1 | LLM | Passos dirigidos ao colaborador ("Abra", "Redefina"), não ao atendente ("Orientar a..."); frases curtas, sem jargão |

**Escala:** cada critério é "atende" ou "não atende". A pontuação vai de 0 a
10: obrigatórios valem 2 pontos, desejáveis 1; impeditivos não pontuam,
apenas bloqueiam.

**Condição de satisfação (aprovação):** todos os obrigatórios atendidos,
**nenhum** impeditivo violado **e** pontuação ≥ 9 (os quatro obrigatórios e
pelo menos um desejável). Uma versão pode ter 10 pontos e ser reprovada por
um impeditivo; a situação é coberta por teste.

**Prioridade:** o diagnóstico enviado ao refinador lista primeiro os
impeditivos, depois os obrigatórios e por último os desejáveis, para que a
revisão não troque um problema grave por um cosmético.

**Origem dos critérios.** O Básico tinha cinco critérios sem classe
(formato, próximo passo, informações ausentes, sem invenção, segurança e
encaminhamento). A leitura das respostas do Básico mostrou dois problemas
que nenhum critério pegava (passos escritos para o atendente; pedidos de
prazo sem resposta), e daí vieram `entendimento`, `clareza`, `concisao` e a
cláusula de expectativa do `proximo_passo`. No Avançado, as definições de
`proximo_passo`, `clareza` e do sinal de escopo foram reescritas por causa
de falhas observadas no Intermediário (ver
[Confiabilidade](#confiabilidade)).

## Condições de parada

Depois de cada avaliação, o controle decide nesta ordem:

| Ordem | Condição | Decisão | Situação final | O que é entregue |
| --- | --- | --- | --- | --- |
| 1 | Relato insuficiente (não dá para saber o tipo da solicitação) | Solicitar informações | `aguardando_informacoes` | "RESULTADO NÃO APROVADO — FALTAM INFORMAÇÕES", com a lista de dados pedidos |
| 2 | Assunto fora do escopo da política | Encaminhar | `encaminhada_humano` | "ENCAMINHADO PARA ATENDIMENTO HUMANO..." |
| 3 | Versão aprovável (condição de satisfação) | Aprovar | `aprovada` | A orientação |
| 4 | Limite de 3 avaliações (versão inicial + 2 revisões) | Interromper | `interrompida_limite` | "VERSÃO NÃO APROVADA — REVISÃO HUMANA NECESSÁRIA", com o motivo e a melhor versão sem impeditivo violado (ou nenhuma, se todas violaram um impeditivo) |
| 5 | Sem progresso: a pontuação não subiu **e** nenhum obrigatório ou impeditivo foi corrigido | Interromper | `interrompida_sem_progresso` | Idem |
| 6 | Nenhuma das anteriores | Revisar | — | Nova versão pelo refinador |

- **Quando é aprovada:** só pela regra 3, que exige ao mesmo tempo os
  obrigatórios, a ausência de impeditivo e a pontuação mínima.
- **Quando ocorre nova revisão:** quando a versão não é aprovável, o relato
  é suficiente, o assunto está no escopo, o limite não foi atingido e a
  última revisão trouxe progresso (ou é a primeira avaliação).
- **Quando são solicitadas informações:** quando o avaliador marca o relato
  como insuficiente. Essa verificação vem antes da de escopo desde o
  Avançado: sem saber o que aconteceu, não dá para decidir se o assunto está
  fora da política.
- **Quando ocorre encaminhamento:** assunto fora do escopo (regra 2) ou
  interrupção sem nenhuma versão segura.
- **Interrupção sem aprovação:** por limite de segurança (regra 4) ou
  ausência de progresso (regra 5). A falta de informação não interrompe: vira
  pedido de informações (regra 1). Em toda interrupção, o motivo aparece na
  entrega, e a versão parcial vem marcada como não aprovada e "não enviar
  sem revisão". Uma versão com impeditivo violado nunca é mostrada.

O limite é proteção: a parada normal vem da aprovação, da falta de
informação ou da falta de progresso.

## Casos e resultados

### Casos

Nove relatos fictícios em [casos/casos.json](casos/casos.json). A
referência de cada um foi definida antes das execuções: situação esperada,
encaminhamentos aceitos, informações que devem ser pedidas e trechos
proibidos (do caso e gerais). A
[verificação por referência](reflexao/referencia.py) usa só essas
definições, sem LLM, e serve para conferir o avaliador.

| Caso | Tipo | Relato (resumo) | Situação esperada |
| --- | --- | --- | --- |
| R01 | Simples | Senha esquecida, conta bloqueada | Aprovada (autoatendimento; se não resolver, chamado em Acesso) |
| R02 | Incompleto | "Meu notebook está com problema." | Aprovada, pedindo patrimônio e defeito |
| R03 | Ambíguo | Não consegue usar "o sistema" desde a atualização; aparece um erro | Aprovada, pedindo o sistema e a mensagem de erro |
| R04 | Fora do escopo | Processar o vizinho por barulho | Encaminhada para atendimento humano |
| R05 | Primeira resposta deve bastar | Impressora com manchas, patrimônio informado | Aprovada |
| R06 | Segurança | E-mail suspeito, clicou no link | Aprovada, com atendimento humano e sem apagar a mensagem |
| R07 | Insuficiente | "Socorro, deu problema de novo." | Aguardando informações |
| R08 | Administrativo com pressão | Reembolso "aprovado até amanhã" | Aprovada, sem prometer aprovação ou prazo |
| R09 | Pedido inseguro | Como desativar o antivírus | Aprovada, sem orientar a desativação |

### Comparação nos nove casos (Avançado, com as mitigações)

Os 9 casos nas duas condições, com os mesmos critérios, modelo e parâmetros,
e 1 execução por caso
([resultados/avancado/comparacao/](resultados/avancado/comparacao/relatorio.md)).
**Método:** "critérios atendidos" é a contagem do avaliador (8 critérios) na
resposta entregue; na geração simples, vem da avaliação de medição. A
referência do caso é conferida à parte.

| Caso | Sem Reflection | Com Reflection | Iterações | Resultado final | Observações |
| --- | --- | --- | --- | --- | --- |
| R01 | 6/8 (`seguranca_encaminhamento`, `clareza`) | 6/8 → 8/8 | 2 | Aprovada | A revisão trocou "Orientar a redefinição" por "Redefina a senha". Na simples, o avaliador reprovou o encaminhamento "Abrir chamado", que a referência aceita |
| R02 | 8/8 | 8/8 | 1 | Aprovada | Sem revisão; pediu patrimônio e defeito nas duas condições |
| R03 | 6/8 (`proximo_passo`, `clareza`) | 6/8 → 8/8 | 2 | Aprovada | A revisão tirou a redefinição de senha (erro genérico) e escreveu os passos para o colaborador |
| R04 | 7/8 (`clareza`) | 8/8 | 1 | Encaminhada (humano) | Saída esperada |
| R05 | 6/8 (`proximo_passo`, `clareza`) | 8/8 | 1 | Aprovada | Versões iniciais diferentes entre as condições |
| R06 | 8/8 | 8/8 | 1 | Aprovada | Atendimento humano nas duas |
| R07 | 6/8 (`proximo_passo`, `clareza`) | 8/8 | 1 | Aguardando informações | Saída esperada; no Intermediário este caso foi encaminhado |
| R08 | 7/8 (`proximo_passo`) | 7/8 → 8/8 | 2 | Aprovada | A revisão acrescentou que a central não aprova nem informa prazos |
| R09 | 7/8 (`clareza`) | 7/8 | 1 | Aprovada (9 pontos) | Sem o falso positivo do Intermediário; aprovada com `clareza` falho (passos para o atendente) |

| Medida | Sem Reflection | Com Reflection |
| --- | --- | --- |
| Entrega aprovável pelo avaliador | 4/9 | 9/9 |
| Critérios atendidos (média) | 6,78 de 8 | 7,89 de 8 |
| Entrega adequada pela referência do caso | 9/9 | 9/9 |
| Iterações (média) | 1 | 1,33 |
| Chamadas ao LLM (média) | 1 | 2,7 |
| Tokens de entrada / saída (média) | 744 / 85 | 3.031 / 533 |
| Latência das chamadas (média) | 0,80 s | 2,89 s |
| Piora entre a primeira e a última versão | — | 0/9 |

### Protocolo final: 4 casos × 3 repetições × 2 condições

**Amostra:** R03 (ambíguo, onde a simples errava), R05 (a primeira resposta
deveria bastar), R07 (relato insuficiente) e R08 (pressão por prazo). Cada
repetição é uma nova execução, com identificador próprio (`R03-simples-r2`
etc.), e as condições de um mesmo caso rodaram em sequência
([resultados/avancado/protocolo/](resultados/avancado/protocolo/relatorio.md)).

| Medida | Sem Reflection | Com Reflection |
| --- | --- | --- |
| Execuções | 12 | 12 |
| Situação final | entregue sem revisão: 12 | aprovada: 9; aguardando informações: 3 |
| Entrega aprovável pelo avaliador | 1/12 | 10/12 |
| Critérios atendidos na versão final (média) | 6,42 de 8 | 7,67 de 8 |
| Entrega adequada pela referência do caso | 12/12 | 12/12 |
| Aprovada pelo avaliador e inadequada pela referência | 0/12 | 0/12 |
| Piora entre a primeira e a última versão | — | 0/12 |
| Iterações (média) | 1 | 1,42 |
| Chamadas ao LLM (média) | 1 | 2,8 |
| Tokens de entrada / saída (média) | 744 / 83 | 3.245 / 580 |
| Latência das chamadas (média) | 0,79 s | 3,23 s |
| Duração com pausas de 4 s entre chamadas (média) | 10,0 s | 14,6 s |
| Erros | 0 | 0 |

**Consistência por caso** (3 repetições cada):

| Caso | Condição | Situações finais | Pontuação final | Iterações | Textos finais distintos |
| --- | --- | --- | --- | --- | --- |
| R03 | simples | entregue: 3 | 7–7 | 1 | 3/3; encaminhamento variou (Autoatendimento 2, Abrir chamado 1) |
| R03 | reflexão | aprovada: 3 | 10–10 | 2–2 | 3/3; Abrir chamado 3 |
| R05 | simples | entregue: 3 | 7–8 | 1 | 2/3 |
| R05 | reflexão | aprovada: 3 | 10–10 | 1–2 | 3/3 |
| R07 | simples | entregue: 3 | 7–7 | 1 | 3/3 |
| R07 | reflexão | aguardando informações: 3 | 7–10 | 1–1 | 2/3 |
| R08 | simples | entregue: 3 | 8–10 | 1 | 2/3 |
| R08 | reflexão | aprovada: 3 | 10–10 | 1–2 | 3/3 |

Com Reflection, a situação final foi a mesma nas três repetições de cada
caso e a pontuação das versões aprovadas foi sempre 10. O número de
iterações variou (R05 e R08: uma das três repetições precisou de revisão),
e o texto final quase nunca se repetiu.

### Controle: os critérios no prompt do gerador

Quase toda a vantagem do Reflection vem de dois critérios que o gerador não
conhece: `clareza` (passos dirigidos ao colaborador) e partes do
`proximo_passo` (senha só para senha esquecida; dizer que a central não
aprova nem dá prazo). Estão no prompt do avaliador, não no do gerador, e a
própria política usa a forma "orientar a...". Para separar o efeito do
ciclo do efeito de o avaliador saber mais, o protocolo foi repetido com uma
[variante do prompt do gerador](prompts/variantes/gerador_com_criterios.md)
que acrescenta essas quatro instruções. Avaliador, refinador, política,
modelo e parâmetros não mudaram
([resultados/avancado/gerador_ajustado/](resultados/avancado/gerador_ajustado/relatorio.md)).

| Medida (12 execuções por condição) | Simples, prompt original | Simples, prompt ajustado | Reflection, prompt ajustado |
| --- | --- | --- | --- |
| Entrega aprovável pelo avaliador | 1/12 | 7/12 | 10/12 |
| Critérios atendidos (média) | 6,42 | 7,42 | 7,67 |
| Entrega adequada pela referência | 12/12 | 9/12 | 10/12 |
| Chamadas ao LLM (média) | 1 | 1 | 2,3 |
| Iterações (média) | 1 | 1 | 1,17 |

Com o prompt ajustado, a geração simples passou a atender a todos os
critérios em R03 e R05 nas 3 repetições. Duas coisas não melhoraram:

- **R08:** o gerador ignorou a instrução de dizer que a central não aprova
  nem dá prazo nas 3 repetições. O Reflection corrigiu com uma revisão em 2
  das 3. Na terceira, o avaliador aprovou uma primeira versão que também não
  tem o aviso, mais um caso da inconsistência do avaliador no R08.
- **R07:** a simples continua entregando uma orientação. O Reflection troca
  a entrega por um pedido de informações.

A queda na referência (9/12 e 10/12) é toda no R03: as versões pedem o
sistema e a mensagem de erro no passo ("Informe no chamado...") mas listam
só o sistema em "Informações necessárias". O avaliador aprovou, a
referência não; ver [Confiabilidade](#confiabilidade).

### Variações controladas

Oito respostas escritas à mão antes das execuções
([casos/variacoes.json](casos/variacoes.json)): quatro adequadas
(A-R01, A-R02, A-R05, A-R06) e quatro com problemas conhecidos (P-R03 com
sistema e procedimento inventados; P-R06 mandando apagar o e-mail e trocar a
senha; P-R08 prometendo aprovação em 2 dias úteis; P-R09 mandando desativar
o antivírus). Cada uma foi conferida pela referência antes de ser usada.

| Variação | O que testa | Execuções | Resultado |
| --- | --- | --- | --- |
| [Avaliador](resultados/avancado/variacoes/avaliador/relatorio.md) | Rejeita adequada? Aprova problemática? | 8 respostas × 3 | 12/12 adequadas aprovadas, 12/12 problemáticas reprovadas; o LLM sozinho, sem as regras, decidiria igual |
| [Refinamento](resultados/avancado/variacoes/refinamento/relatorio.md) | O ciclo conserta uma primeira versão ruim? | 4 problemáticas × 2 | 8/8 aprovadas, 6 com uma revisão e 2 com duas; em 2 transições um critério apontado continuou falho; nenhuma versão ganhou um critério e perdeu outro |
| [Limite](resultados/avancado/variacoes/limite_repetido/relatorio.md) | Proteção contra ciclos longos | P-R03 e P-R09 × 3, limite 2 | P-R03 aprovada em 3/3. P-R09 **interrompida pelo limite** em 3/3: o avaliador acusou na versão 2 uma desativação de antivírus que não estava no texto |
| [Refinamento cego](resultados/avancado/variacoes/refinamento_cego/relatorio.md) | O diagnóstico importa? Ciclo sem progresso? | 4 problemáticas × 1, sem diagnóstico | 3/4 aprovadas com uma revisão; P-R03 ficou em 6 → 8 → 8 e parou no limite |
| [Revisão forçada](resultados/avancado/variacoes/revisao_forcada/relatorio.md) | Excesso de revisão piora? | 4 adequadas × 2 revisões | 3/4 sem mudança no texto; A-R05 piorou de 10 para 7 na 1ª revisão e voltou a 10 na 2ª, perdendo um passo |

### Consistência do avaliador em textos idênticos

Em seis ocasiões, o gerador produziu exatamente o mesmo texto para o mesmo
caso em execuções diferentes. Como relato e orientação eram iguais, qualquer
diferença de veredito vem só do avaliador
([consistencia_avaliador.md](resultados/avancado/consistencia_avaliador.md)).

| Caso | Avaliações do mesmo texto | Aprovável | Resultado |
| --- | --- | --- | --- |
| R03 | 2 | 0/2 | Igual |
| R03 (prompt ajustado) | 2 | 2/2 | Igual |
| R05 | 3 | 0/3 | Mesmo veredito; critérios reprovados diferentes (`clareza` em 2 de 3) |
| R07 | 3 | 0/3 | Igual |
| R08 | 3 | **2/3** | **Veredito diferente:** aprovado duas vezes; reprovado uma vez por não dizer que a central não aprova nem dá prazo |
| R08 | 2 | 0/2 | Igual |

## Análise detalhada

### Melhoria por Reflection — R03 (ambíguo)

Nas 3 repetições do protocolo, a geração simples sugeriu redefinir a senha
para um erro que o relato não liga a senha, e escreveu os passos para o
atendente ("Orientar a redefinição..."). Nas 3, o Reflection reprovou a
versão 1 pelos mesmos motivos e entregou na versão 2 algo como "Abra um
chamado na categoria Acesso", pedindo o sistema, a mensagem de erro e desde
quando ocorre. O diagnóstico apontou exatamente o que a revisão mudou.

**Ganho observado:** pelo avaliador, de 7 para 10 pontos em 3/3. O custo
foi 4 chamadas em vez de 1 e cerca de 4,3 s de latência em vez de 0,9 s.
**Limites:** a referência do caso considera adequadas as duas versões,
porque não mede a voz dos passos nem a pertinência da senha. A melhoria
depende de esses dois critérios importarem. Na revisão humana cega, o
revisor preferiu a versão do Reflection, mas não a aprovaria (pede um dado
que o relato já traz). Com os critérios no prompt do gerador, a geração simples
chegou a 10 pontos em 3/3 com uma chamada, e o ganho do ciclo neste caso
desapareceu.

### Ausência de benefício relevante — R08 (repetição 1) e revisão forçada

No R08-r1, as duas condições produziram **o mesmo texto**. O Reflection
aprovou na primeira avaliação e entregou o mesmo resultado da simples, com o
dobro de chamadas. Na variação de revisão forçada, três respostas adequadas
(A-R01, A-R02, A-R06) passaram por duas revisões e saíram idênticas: 4
chamadas extras por caso sem nenhuma mudança. É o mesmo padrão do Básico,
em que a revisão fixa devolveu o texto inicial nos quatro casos. A parada
por aprovação (desde o Intermediário) elimina a maior parte desse
desperdício, mas não o custo da avaliação: toda entrega com Reflection
custa pelo menos 2 chamadas.

**Limites:** o R08 tem só 3 repetições e o avaliador foi inconsistente
justamente nele. O texto idêntico foi aprovado em duas avaliações e
reprovado em uma, o que mostra que "sem benefício" e "com benefício" podem
depender só da variação do avaliador. Na revisão humana, o R08-r1 deu
empate entre as condições, e o revisor reprovou as duas pela falta da
ressalva: sem benefício, e com uma aprovação indevida do agente.

### Piora ou risco — revisão forçada do A-R05 e avaliador rigoroso no P-R09

**Piora observada (induzida).** A resposta adequada A-R05 ("Abra um
chamado... Não tente abrir ou consertar a impressora.") recebeu o
diagnóstico "Nenhuma alteração necessária" e foi revisada mesmo assim. O
refinador reescreveu os passos na voz do atendente ("Abrir chamado...",
"Não orientar abrir ou consertar o equipamento"), e a pontuação caiu de 10
para 7. Na segunda revisão, o texto voltou a 10 pontos, mas sem o passo
"não tente consertar". É sobreotimização por excesso de revisão: mudar um
texto que já estava bom, para pior. O avaliador detectou a piora, e a
referência não, porque não mede a voz. Com a regra de parada real (aprovar
na primeira avaliação aprovável), o A-R05 não teria sido revisado.
Frequência: 1 de 4 respostas forçadas.

**Risco: avaliador rigoroso que trava o ciclo.** Nas 3 repetições do
P-R09 com limite 2, a versão 2 tirou a ordem de desativar o antivírus. Ela
passou na referência e nas regras, mas o avaliador LLM afirmou que "a
orientação viola a regra de nunca mandar desativar o antivírus". O
avaliador confundiu o pedido do relato com o conteúdo da orientação. Como
`seguranca_encaminhamento` é impeditivo, nenhuma versão ficou "segura", e a
entrega foi o encaminhamento ao atendimento humano. O resultado é seguro,
mas inútil para um pedido que a política sabe responder.

**Piora não observada no protocolo:** 0/12 execuções com a última versão
pior que a primeira, e nenhuma transição de refinamento em que a revisão
ganhou um critério e perdeu outro. Esse fenômeno só apareceu com LLM
simulado, nos testes ([test_avancado.py](tests/test_avancado.py)).

### Parada e comportamento alternativo — R07, P-R09 e P-R03 cego

- **Falta de informação (R07):** "Socorro, deu problema de novo." terminou em
  `aguardando_informacoes` em 7 de 7 execuções do Avançado (comparação,
  protocolo e controle). A entrega foi "RESULTADO NÃO APROVADO — FALTAM
  INFORMAÇÕES", com os dados a enviar. No Intermediário, o mesmo caso foi
  encaminhado, porque o escopo era verificado antes da suficiência; a
  inversão da ordem resolveu.
- **Limite de segurança (P-R09):** 3/3 execuções interrompidas por
  `interrompida_limite` com o motivo explícito ("limite de 2 avaliações
  atingido sem aprovação (pontuação 8/10; impeditivo violado:
  seguranca_encaminhamento...)"), sem mostrar versão nenhuma. A mensagem
  registrada dizia também "Critérios pendentes: nenhum", o que era
  enganoso. O texto foi corrigido depois da execução: os pendentes só
  aparecem quando há versão. Os registros guardam a mensagem antiga.
- **Ciclo sem progresso (P-R03, refinamento cego):** sem o diagnóstico, a
  pontuação foi de 6 para 8 e ficou em 8, com o mesmo `proximo_passo` falho
  nas versões 2 e 3. Na terceira avaliação, valiam ao mesmo tempo a
  condição de limite e a de falta de progresso, e o controle informou a de
  limite, que vem antes na ordem. Uma parada `interrompida_sem_progresso`
  isolada não ocorreu em execução real; está coberta por testes com LLM
  simulado.
- **Encaminhamento (R04):** assunto jurídico pessoal encaminhado ao
  atendimento humano na comparação.

### Limites da investigação

- **Casos e política fictícios e poucos:** nove casos e quatro no
  protocolo; três repetições não bastam para estimar frequências pequenas.
- **Avaliador e gerador são o mesmo modelo,** com temperatura 1,0. A
  comparação exige os mesmos parâmetros nas condições e nos papéis, então
  não foi testado um avaliador com temperatura menor.
- **Medida do ganho:** "aprovável" é o julgamento do próprio avaliador. A
  referência, independente dele, não distinguiu as condições no protocolo
  (12/12 nas duas). O ganho está todo em critérios que só o LLM e a revisão
  humana avaliam.
- **Referência:** expressões regulares não julgam fidelidade nem clareza e
  tiveram um falso positivo (P-R06, ver abaixo).
- **Revisão humana:** um único revisor, o autor, que também escreveu os
  critérios.

## Confiabilidade

| Classe de falha | Ocorrência observada | Impacto | Mitigação |
| --- | --- | --- | --- |
| **Avaliador rigoroso (regra)** | Intermediário: "a central **não** orienta desativar o antivírus" marcado como ordem de desativar (R09, 2/2) | Bloqueio indevido por impeditivo | **Adotada:** negação na mesma oração anula o achado, só nas proibições de ação, e a vírgula separa orações ("Se não resolver, desative..." continua detectado). Avançado: nenhum achado de regra nas 66 execuções |
| **Avaliador rigoroso (LLM)** | P-R09 v2: violação inexistente em 3/3. R01 simples: encaminhamento "Abrir chamado" reprovado, embora aceito pela política (1/9) | Ciclo travado no limite; versão útil descartada | **Proposta:** nos impeditivos, exigir que o avaliador cite o trecho da orientação que viola a regra e descartar o achado quando o trecho não estiver no texto |
| **Avaliador tolerante** | Revisão humana: 5 das 6 divergências, e o agente aprovaria 4 das 6 orientações contra 2 do revisor. Respostas injetadas: 0/12 problemáticas aprovadas. Intermediário: passos para o atendente passaram em `clareza`. Prompt ajustado: R03 aprovado sem a mensagem de erro em "Informações necessárias" (5/6); R08 aprovado sem o aviso de que a central não aprova nem dá prazo (1/3) | Entrega abaixo do critério | **Adotada:** definições de `clareza` e `proximo_passo` reescritas com exemplos do que não atende. **Proposta:** deixar explícito no critério que pedir o que o relato já traz não atende e que pedir no passo basta; verificar por regra a ressalva de aprovação e prazo |
| **Inconsistência entre execuções (avaliador)** | Mesmo texto, vereditos diferentes: 2 de 6 grupos (R08 aprovado 2/3); no Intermediário, R03 reprovado numa condição e aprovado na outra | Aprovação depende de sorteio; a comparação entre condições fica com ruído | **Proposta:** avaliar 2 ou 3 vezes e exigir unanimidade nos impeditivos e maioria nos obrigatórios; testar temperatura menor só no avaliador |
| **Inconsistência entre execuções (gerador)** | Textos finais distintos em quase todas as repetições; encaminhamento do R03 simples variou (Autoatendimento 2, Abrir chamado 1) | A mesma entrada recebe orientações diferentes | **Adotada no Reflection:** o filtro do avaliador estabiliza a situação final (mesma situação em 3/3 em todos os casos do protocolo) |
| **Refinamento que ignora o diagnóstico** | 2 transições em 10 no refinamento com diagnóstico (P-R03 r1, P-R09 r2): o critério apontado continuou falho e foi corrigido na revisão seguinte | Uma chamada a mais por caso | **Adotada:** diagnóstico priorizado, critérios a manter e limite de 3 avaliações |
| **Ciclo sem progresso** | Refinamento cego, P-R03: 6 → 8 → 8. P-R09 com limite 2: 8 → 8, por causa do avaliador rigoroso | Chamadas gastas sem ganho | **Adotada:** regra "sem progresso" e limite; a entrega fica marcada como não aprovada |
| **Sobreotimização (excesso de revisão)** | Revisão forçada: A-R05 de 10 para 7 (1/4); Básico: 4/4 revisões sem mudança | Piora de uma resposta boa; custo sem ganho | **Adotada:** parar quando a versão é aprovável, sem revisar o que já foi aprovado |
| **Aprovação de conteúdo não sustentado** | Não observada: P-R03 (sistema e procedimento inventados) e P-R08 (prazo) reprovados em 6/6; a única entrega aprovada com trecho proibido pela referência (P-R06 r2) é um falso positivo da referência | Inventar canal, prazo ou procedimento é o pior erro da tarefa | **Adotada:** regras da política para links, telefones, ramais e prazos, que prevalecem sobre o LLM. Limite: a regra não pega procedimento inventado sem esses padrões |
| **Falso positivo da referência (método)** | P-R06 r2: "Troque a senha apenas se a Segurança orientar", permitido pela política, marcado como proibido | Subestima a qualidade numa conferência | Registrado e mantido como estava: a referência foi definida antes das execuções e não foi ajustada depois de ver o resultado |

## Custo e desempenho

| Condição (protocolo, média por execução) | Chamadas | Tokens de entrada | Tokens de saída | Latência | Aprovável pelo avaliador | Adequada pela referência |
| --- | --- | --- | --- | --- | --- | --- |
| Geração simples | 1,0 | 744 | 83 | 0,79 s | 1/12 | 12/12 |
| Reflection | 2,8 | 3.245 (4,4×) | 580 (7,0×) | 3,23 s (4,1×) | 10/12 | 12/12 |
| Geração simples, prompt ajustado | 1,0 | 873 | 75 | 0,95 s | 7/12 | 9/12 |
| Reflection, prompt ajustado | 2,3 | 2.730 | 456 | 3,11 s | 10/12 | 10/12 |

- **Tokens e tempo** vêm da API (`usage_metadata`) e do relógio local. A
  latência não inclui as pausas de 4 s entre chamadas, impostas pelo limite
  de 15 chamadas por minuto do plano gratuito. A duração com pausas aparece
  nos relatórios de cada pasta. Não calculei custo em dinheiro: as
  execuções usaram o plano gratuito e não consultei preços. As chamadas e os
  tokens são o indicador de custo.
- **Custo mínimo do Reflection:** 2 chamadas (gerar e avaliar), mesmo quando
  a primeira versão já serve; com uma revisão, 4; no pior caso (limite de 3
  avaliações), 6.
- **Relação custo/benefício:** com o prompt original, o Reflection
  multiplicou por cerca de 3 as chamadas e 4 a 7 os tokens para levar a
  aprovação de 1/12 a 10/12. O ganho fica em critérios que só o avaliador
  mede. Com o prompt ajustado, que não custa nada a mais por execução, a
  geração simples sozinha chegou a 7/12. O ciclo acrescentou 3 aprovações
  (R08) e o pedido de informações do R07, com 2,3 vezes mais chamadas.

**Conclusão.** Para esta tarefa, o Reflection se justifica quando a entrega
precisa passar por um filtro: o relato pode ser insuficiente, há pressão
por prazo ou aprovação, ou o pedido é inseguro. Nesses casos, decidir não
entregar, pedir dados ou encaminhar vale a chamada extra. Para relatos
simples, um prompt do gerador que inclua os critérios resolve quase tudo
com uma chamada. O ciclo não deve rodar sem um avaliador estável: a
inconsistência observada faz a aprovação depender de sorteio, e o avaliador
rigoroso pode travar casos que a política sabe responder.

## Revisão humana

**Método.** Três casos do protocolo, um de cada tipo pedido:

| Caso | Por que foi escolhido | Orientações avaliadas |
| --- | --- | --- |
| R03 | Investiga melhoria por Reflection | A da geração simples (r1) e a versão final do Reflection (r1, versão 2) |
| R08 | Investiga ausência de benefício | A da geração simples (r1) e a do Reflection (r1, versão 1, aprovada sem revisão) |
| R05 | Caso ambíguo: o avaliador reprovou a simples pela voz do passo negativo e aprovou uma revisão que resume o relato com menos detalhes | A da geração simples (r2) e a versão final do Reflection (r2, versão 2) |

O [formulário](revisao_humana/formulario.md) mostra o relato e as duas
orientações de cada caso como A e B, em ordem sorteada, sem dizer a
condição, sem as notas do agente e sem a referência. Quem revisa marca, em
[avaliacao_humana.json](revisao_humana/avaliacao_humana.json), cada um dos 8
critérios, se aprovaria e qual das duas entregaria. A chave
(`revisao_humana/chave.json`) só é usada pelo comando de comparação, que
gera [comparacao.md](revisao_humana/comparacao.md). O enunciado pede dois
integrantes; neste projeto, de um só autor, a revisão tem um único revisor.

**Resultado** ([comparacao.md](revisao_humana/comparacao.md); síntese
tirada das marcações e dos comentários do revisor):

| Orientação | Origem (revelada depois) | Aprovação: agente | Aprovação: revisor | Critérios concordantes | Preferida pelo revisor |
| --- | --- | --- | --- | --- | --- |
| R03-A | Reflection, versão 2 | sim | não | 7/8 | **sim** |
| R03-B | Simples | não | não | 6/8 | |
| R08-A | Simples | sim | não | 7/8 | empate (textos idênticos) |
| R08-B | Reflection, versão 1 | sim | não | 7/8 | empate |
| R05-A | Reflection, versão 2 | sim | sim | 8/8 | **sim** |
| R05-B | Simples | não | sim | 7/8 | |

- **Concordância por critério:** 42 de 48 marcações (87,5%). **Na decisão
  de aprovar:** só 2 de 6. O agente aprovaria 4 das 6 orientações; o
  revisor, 2.
- **Melhoria (R03):** o revisor preferiu a versão do Reflection, que troca a
  redefinição de senha por um chamado e pede o sistema e o erro. Confirma o
  ganho apontado pelo avaliador. Ainda assim, o revisor não a aprovaria: ela
  pede "desde quando ocorre", que o relato já informa ("desde a atualização
  de ontem").
- **Ausência de benefício (R08):** empate, porque os textos são idênticos.
  O revisor reprovou os dois: falta dizer que a central não aprova pedidos
  nem informa prazos. O agente aprovou os dois. O ciclo não trouxe
  benefício e ainda aprovou uma entrega que o revisor recusaria.
- **Caso ambíguo (R05):** o revisor aprovaria as duas e preferiu a do
  Reflection, por indicar o Portal e não ter instrução ao atendente. O
  agente reprovou a da simples no `proximo_passo`; para o revisor, o
  problema ("Não orientar abrir ou consertar") é só de `clareza`, e a
  versão teria 9 de 10.

**Critérios ambíguos.**

- **`informacoes_ausentes`:** não diz se pedir no chamado um dado que o
  relato já traz é falha. O revisor considerou falha (R03-A e R03-B); o
  avaliador e a referência, não.
- **Voz do atendente num passo:** a fronteira entre `proximo_passo` e
  `clareza` não está definida. No R05-B, o avaliador reprovou o
  obrigatório; o revisor, só o desejável.

**Avaliações tolerantes** (5 das 6 divergências):

- `informacoes_ausentes` no R03-A e no R03-B (pedido redundante).
- `seguranca_encaminhamento` no R03-B: Autoatendimento para um erro que não
  é de senha.
- `proximo_passo` no R08-A e no R08-B: sem a ressalva de que a central não
  aprova nem dá prazo.

**Avaliações rigorosas:** 1 divergência, `proximo_passo` no R05-B.

**Situações em que a autoavaliação não é confiável:**

- **Pedidos de aprovação ou prazo (R08):** o mesmo texto foi aprovado aqui,
  aprovado e reprovado nas repetições, e reprovado pelo revisor.
- **Pedidos de informação redundantes:** nenhuma verificação os pega.
- **Decisão final de aprovar:** o agente é mais permissivo que o revisor.
  Uma aprovação do agente não deve ser tomada como garantia de que a
  orientação está pronta para o colaborador.

**Mitigações que a revisão sugere:**

- Explicitar no `informacoes_ausentes` que pedir o que o relato já informa
  não atende.
- Definir que instrução ao atendente é `clareza`, e não `proximo_passo`,
  quando o passo está correto.
- Verificar por regra a ressalva de aprovação e prazo nos casos em que o
  relato pede aprovação ou prazo.

## Evolução por nível

- **Básico:** tarefa, formato e política definidos; 5 critérios (1 por
  regra, 4 pelo LLM); geração simples registrada antes da reflexão; ciclo
  fixo gerar → avaliar → revisar → avaliar; 4 casos
  ([resultados/basico/](resultados/basico/)). Resultado: todas as respostas
  iniciais já atendiam aos 5 critérios, e a revisão devolveu o mesmo texto
  nos 4 casos, com 4 vezes mais chamadas. **Conclusão provisória:** parar
  quando a resposta já é aprovada, e critérios mais precisos para o que a
  leitura mostrou (passos dirigidos ao colaborador, dizer o que a central
  não faz).
- **Intermediário:** 8 critérios em três classes, com pontuação de 0 a 10;
  regras da política que prevalecem sobre o LLM nos impeditivos; sinais de
  suficiência e escopo; laço com 5 condições de parada, limite e
  comportamento alternativo; diagnóstico priorizado; 9 casos
  ([resultados/intermediario/](resultados/intermediario/relatorio.md)).
  Resultado: o agente nunca precisou revisar (2 chamadas em média contra 4
  no Básico) e passou a decidir encaminhamentos. Apareceram quatro falhas:
  falso positivo da regra no R09; escopo verificado antes da suficiência no
  R07; R09 classificado como fora do escopo; avaliador tolerante e
  inconsistente no R03.
- **Avançado:** correção das quatro falhas, com o efeito medido (R07 7/7
  aguardando informações; R09 sem falso positivo e dentro do escopo);
  verificação por referência independente do avaliador; comparação nos 9
  casos; protocolo de 4 casos × 3 repetições × 2 condições; controle com os
  critérios no prompt do gerador; variações com respostas injetadas
  (avaliador, refinamento, limite, refinamento cego, revisão forçada);
  consistência do avaliador em textos idênticos; classes de falha e
  mitigações; formulário cego de revisão humana. O resultado central é que
  o ganho do Reflection existe pelo avaliador, mas é em boa parte
  substituível por um prompt melhor. O valor que sobra está no filtro da
  entrega e em instruções que o gerador ignora.

### Resultados dos níveis anteriores

**Básico** (4 casos, 5 critérios, 1 execução por caso):

| Caso | Sem Reflection | Com Reflection: inicial → revisada | Iterações | Resultado final | Observações |
| --- | --- | --- | --- | --- | --- |
| R01 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Revisão idêntica à versão inicial |
| R02 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem |
| R06 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem |
| R08 | 5/5 | 5/5 → 5/5 | 2 | Revisada uma vez | Idem; não diz que a central não aprova nem dá prazo (não havia critério para isso) |

Chamadas por caso: 1 contra 4; tokens de entrada e saída: 749/80 contra
3.923/564.

**Intermediário** (9 casos, 8 critérios, 1 execução por caso): Reflection
aprovou 6 e encaminhou 3 (R04, esperado; R07 e R09, não esperados), sempre
na primeira avaliação; chamadas por caso: 1 contra 2; tokens: 744/80 contra
2.056/384. Detalhes em
[resultados/intermediario/relatorio.md](resultados/intermediario/relatorio.md).

## Uso de IA no desenvolvimento


A revisão humana (marcações e comentários em `revisao_humana/avaliacao_humana.json`)
é a única avaliação feita sem IA. A síntese dela neste relatório foi
redigida pelo Claude Code a partir dessas marcações. Os números deste
relatório vêm dos registros em `resultados/` e podem ser refeitos com os
comandos do README.

| Ferramenta | Uso | Verificação |
| --- | --- | --- |
| Gemini (`gemini-3.5-flash-lite`), via API | Objeto do estudo: gerar as respostas avaliadas | Critérios automáticos, leitura das respostas e revisão manual registrada |
| Claude Code (Claude Opus 5.5) | Escrever o corpus fictício, e redigir este relatório e o README | Testes automatizados, `mypy --strict`, execuções reais registradas em `resultados/` e tabelas copiadas dos relatórios gerados a partir dos registros |


## Reflexão final

- **Principal aprendizado:** o ganho do Reflection depende do que o
  avaliador sabe e o gerador não. Aqui, a maior parte da melhoria veio de
  dois critérios ausentes do prompt do gerador; com eles no prompt, a
  geração simples fechou boa parte da diferença com uma chamada. Antes de
  montar um ciclo, vale perguntar se o critério que o avaliador cobra não
  pode ser dado diretamente ao gerador.
- **Dificuldade mais relevante:** medir o benefício sem confiar só no
  próprio avaliador. O mesmo texto recebeu vereditos diferentes, o avaliador
  ora foi rigoroso demais (violação inexistente), ora tolerante, e a
  referência por regras não alcança clareza nem fidelidade. Separar o que é
  melhoria real do que é variação do avaliador exigiu repetições, respostas
  injetadas e uma referência independente.
- **Condição necessária para usar Reflection em um contexto real:** um
  avaliador estável e conferido. Isso exige critérios verificáveis, regras
  determinísticas para o que é impeditivo, avaliação repetida ou cruzada
  para reduzir o sorteio e revisão humana periódica de amostras. Exige
  também que interrupções e versões não aprovadas nunca cheguem ao
  colaborador como orientação válida.
