# Variações controladas

- **Início / fim:** 2026-12-26T17:03:19-03:00 / 2026-12-26T17:03:38-03:00
- **Variação:** variacao:refinamento; **respostas:** P-R03; **repetições:** 1
- **Modelo e parâmetros:** {'modelo': 'gemini-3.5-flash-lite', 'temperatura': 1.0, 'top_p': 0.95, 'max_tokens': 1024, 'pensamento': 'minimal'}
- **Prompts (sha256):** {'gerador': '12d1e542f3cf', 'refinador': '8907b4b17caa', 'avaliador': '2c9e08c7ee7f'}
- **Agente:** {'tipo': 'iterativo', 'max_avaliacoes': 2, 'pontuacao_minima': 9, 'parada': 'relato insuficiente → solicitar informações; fora do escopo → encaminhar; aprovável → aprovar; limite → interromper; sem progresso → interromper; senão → revisar'}
- **Respostas injetadas:** `casos/variacoes.json` (escritas antes das execuções)

## Refinamento a partir de respostas injetadas

O ciclo começa avaliando a resposta injetada (versão 1). **Ignorou o diagnóstico**: critério apontado como falho que continuou falho na versão seguinte. **Ganhou e perdeu**: a versão seguinte corrigiu um critério e passou a violar outro.

| Execução | Tipo | Situação final | Versões | Pontuação por versão | Referência por versão | Ignorou o diagnóstico | Ganhou e perdeu | Entrega pela referência |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P-R03-refinamento-r1 | problematica | aprovada | 2 | 5 → 10 | falha → ok | — | — | adequada |
