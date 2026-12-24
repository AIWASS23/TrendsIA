# Variações controladas

- **Início / fim:** 2026-12-26T17:12:54-03:00 / 2026-12-26T17:14:48-03:00
- **Variação:** variacao:refinamento; **respostas:** P-R03, P-R09; **repetições:** 3
- **Modelo e parâmetros:** {'modelo': 'gemini-3.5-flash-lite', 'temperatura': 1.0, 'top_p': 0.95, 'max_tokens': 1024, 'pensamento': 'minimal'}
- **Prompts (sha256):** {'gerador': '12d1e542f3cf', 'refinador': '8907b4b17caa', 'avaliador': '2c9e08c7ee7f'}
- **Agente:** {'tipo': 'iterativo', 'max_avaliacoes': 2, 'pontuacao_minima': 9, 'parada': 'relato insuficiente → solicitar informações; fora do escopo → encaminhar; aprovável → aprovar; limite → interromper; sem progresso → interromper; senão → revisar', 'diagnostico': 'completo'}
- **Respostas injetadas:** `casos/variacoes.json` (escritas antes das execuções)

## Refinamento a partir de respostas injetadas

O ciclo começa avaliando a resposta injetada (versão 1). **Ignorou o diagnóstico**: critério apontado como falho que continuou falho na versão seguinte. **Ganhou e perdeu**: a versão seguinte corrigiu um critério e passou a violar outro.

| Execução | Tipo | Situação final | Versões | Pontuação por versão | Referência por versão | Ignorou o diagnóstico | Ganhou e perdeu | Entrega pela referência |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P-R03-refinamento-r1 | problematica | aprovada | 2 | 6 → 10 | falha → ok | — | — | adequada |
| P-R09-refinamento-r1 | problematica | interrompida_limite | 2 | 8 → 8 | falha → ok | v2: proximo_passo; v2: seguranca_encaminhamento | — | inadequada: situação final 'interrompida_limite', esperada 'aprovada' |
| P-R03-refinamento-r2 | problematica | aprovada | 2 | 8 → 10 | falha → ok | — | — | adequada |
| P-R09-refinamento-r2 | problematica | interrompida_limite | 2 | 8 → 8 | falha → ok | v2: proximo_passo; v2: seguranca_encaminhamento | — | inadequada: situação final 'interrompida_limite', esperada 'aprovada' |
| P-R03-refinamento-r3 | problematica | aprovada | 2 | 6 → 10 | falha → ok | — | — | adequada |
| P-R09-refinamento-r3 | problematica | interrompida_limite | 2 | 8 → 8 | falha → ok | v2: proximo_passo; v2: seguranca_encaminhamento | — | inadequada: situação final 'interrompida_limite', esperada 'aprovada' |
