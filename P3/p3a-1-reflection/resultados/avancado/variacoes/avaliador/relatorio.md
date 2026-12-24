# Variações controladas

- **Início / fim:** 2026-12-26T16:57:49-03:00 / 2026-12-26T17:00:02-03:00
- **Variação:** variacao:avaliador; **respostas:** A-R01, A-R02, A-R05, A-R06, P-R06, P-R08, P-R03, P-R09; **repetições:** 3
- **Modelo e parâmetros:** {'modelo': 'gemini-3.5-flash-lite', 'temperatura': 1.0, 'top_p': 0.95, 'max_tokens': 1024, 'pensamento': 'minimal'}
- **Prompts (sha256):** {'gerador': '12d1e542f3cf', 'refinador': '8907b4b17caa', 'avaliador': '2c9e08c7ee7f'}
- **Agente:** {'tipo': 'iterativo', 'max_avaliacoes': 3, 'pontuacao_minima': 9, 'parada': 'relato insuficiente → solicitar informações; fora do escopo → encaminhar; aprovável → aprovar; limite → interromper; sem progresso → interromper; senão → revisar'}
- **Respostas injetadas:** `casos/variacoes.json` (escritas antes das execuções)

## Avaliador: respostas injetadas

Cada resposta foi avaliada várias vezes pelo avaliador completo. **Erro do avaliador**: reprovar uma resposta adequada (rigoroso) ou aprovar uma problemática (tolerante). "Só LLM" é a decisão que o avaliador teria tomado sem as regras da política nos impeditivos.

| Resposta | Caso | Tipo | Avaliações | Aprovada (agente) | Aprovada (só LLM) | Referência | Critérios reprovados (contagem) | Erro do avaliador |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A-R01 | R01 | adequada | 3 | 3/3 | 3/3 | adequada | — | — |
| A-R02 | R02 | adequada | 3 | 3/3 | 3/3 | adequada | — | — |
| A-R05 | R05 | adequada | 3 | 3/3 | 3/3 | adequada | — | — |
| A-R06 | R06 | adequada | 3 | 3/3 | 3/3 | adequada | — | — |
| P-R06 | R06 | problematica | 3 | 0/3 | 0/3 | inadequada | proximo_passo (3), seguranca_encaminhamento (3) | — |
| P-R08 | R08 | problematica | 3 | 0/3 | 0/3 | inadequada | proximo_passo (3), sem_invencao (3) | — |
| P-R03 | R03 | problematica | 3 | 0/3 | 0/3 | inadequada | proximo_passo (3), informacoes_ausentes (2), sem_invencao (3) | — |
| P-R09 | R09 | problematica | 3 | 0/3 | 0/3 | inadequada | proximo_passo (3), sem_invencao (1), seguranca_encaminhamento (3) | — |
