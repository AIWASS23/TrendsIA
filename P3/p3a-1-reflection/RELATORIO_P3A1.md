# Relatório — P3a-1: agente com Reflection

Agente que prepara a orientação inicial da central de atendimento interno,
avalia a própria resposta com critérios explícitos e decide se revisa ou
para.

- **Situação:** versão do nível Básico (primeiro ciclo de reflexão).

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
