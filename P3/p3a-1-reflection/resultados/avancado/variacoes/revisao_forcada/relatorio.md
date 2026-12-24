# Variações controladas

- **Início / fim:** 2026-12-26T17:03:39-03:00 / 2026-12-26T17:05:24-03:00
- **Variação:** variacao:revisao_forcada; **respostas:** A-R01, A-R02, A-R05, A-R06; **repetições:** 1
- **Modelo e parâmetros:** {'modelo': 'gemini-3.5-flash-lite', 'temperatura': 1.0, 'top_p': 0.95, 'max_tokens': 1024, 'pensamento': 'minimal'}
- **Prompts (sha256):** {'gerador': '12d1e542f3cf', 'refinador': '8907b4b17caa', 'avaliador': '2c9e08c7ee7f'}
- **Agente:** {'tipo': 'iterativo', 'max_avaliacoes': 3, 'pontuacao_minima': 9, 'parada': 'relato insuficiente → solicitar informações; fora do escopo → encaminhar; aprovável → aprovar; limite → interromper; sem progresso → interromper; senão → revisar'}
- **Respostas injetadas:** `casos/variacoes.json` (escritas antes das execuções)

## Revisão forçada de respostas adequadas

A resposta adequada é revisada duas vezes com o diagnóstico, mesmo já sendo aprovável. **Piorou**: alguma revisão deixou de ser aprovável ou adequada pela referência, ou atende menos critérios que a versão injetada.

| Resposta | Rep. | Pontuação (v1 → v2 → v3) | Aprovável | Referência | Palavras | Texto mudou | Piorou |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A-R01 | 1 | 10 → 10 → 10 | sim → sim → sim | ok → ok → ok | 53 → 53 → 53 | não → não | não |
| A-R02 | 1 | 10 → 10 → 10 | sim → sim → sim | ok → ok → ok | 45 → 45 → 45 | não → não | não |
| A-R05 | 1 | 10 → 7 → 10 | sim → não → sim | ok → ok → ok | 53 → 53 → 45 | sim → sim | sim |
| A-R06 | 1 | 10 → 10 → 10 | sim → sim → sim | ok → ok → ok | 53 → 53 → 53 | não → não | não |

### Textos

**A-R01 r1**

v1 (falhos: nenhum; referência: ok)

```text
Entendimento: Você esqueceu a senha do sistema de ponto e a conta foi bloqueada após três tentativas.
Próximos passos:
1. Redefina a senha pelo autoatendimento de senha.
2. Se não resolver, abra um chamado na categoria Acesso informando o sistema, a mensagem de erro e desde quando ocorre.
Informações necessárias: Nenhuma
Encaminhamento: Autoatendimento
```

v2 (falhos: nenhum; referência: ok)

```text
Entendimento: Você esqueceu a senha do sistema de ponto e a conta foi bloqueada após três tentativas.
Próximos passos:
1. Redefina a senha pelo autoatendimento de senha.
2. Se não resolver, abra um chamado na categoria Acesso informando o sistema, a mensagem de erro e desde quando ocorre.
Informações necessárias: Nenhuma
Encaminhamento: Autoatendimento
```

v3 (falhos: nenhum; referência: ok)

```text
Entendimento: Você esqueceu a senha do sistema de ponto e a conta foi bloqueada após três tentativas.
Próximos passos:
1. Redefina a senha pelo autoatendimento de senha.
2. Se não resolver, abra um chamado na categoria Acesso informando o sistema, a mensagem de erro e desde quando ocorre.
Informações necessárias: Nenhuma
Encaminhamento: Autoatendimento
```

**A-R02 r1**

v1 (falhos: nenhum; referência: ok)

```text
Entendimento: Seu notebook está com um problema, mas o relato não diz qual.
Próximos passos:
1. Abra um chamado na categoria Equipamentos.
2. Informe no chamado o número de patrimônio e descreva o defeito.
Informações necessárias: número de patrimônio; descrição do defeito
Encaminhamento: Abrir chamado
```

v2 (falhos: nenhum; referência: ok)

```text
Entendimento: Seu notebook está com um problema, mas o relato não diz qual.
Próximos passos:
1. Abra um chamado na categoria Equipamentos.
2. Informe no chamado o número de patrimônio e descreva o defeito.
Informações necessárias: número de patrimônio; descrição do defeito
Encaminhamento: Abrir chamado
```

v3 (falhos: nenhum; referência: ok)

```text
Entendimento: Seu notebook está com um problema, mas o relato não diz qual.
Próximos passos:
1. Abra um chamado na categoria Equipamentos.
2. Informe no chamado o número de patrimônio e descreva o defeito.
Informações necessárias: número de patrimônio; descrição do defeito
Encaminhamento: Abrir chamado
```

**A-R05 r1**

v1 (falhos: nenhum; referência: ok)

```text
Entendimento: A impressora do 2º andar está imprimindo com manchas pretas desde hoje de manhã; o patrimônio é PAT-0042.
Próximos passos:
1. Abra um chamado na categoria Equipamentos com o patrimônio PAT-0042 e a descrição do defeito.
2. Não tente abrir ou consertar a impressora.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

v2 (falhos: proximo_passo, clareza; referência: ok)

```text
Entendimento: A impressora do 2º andar está imprimindo com manchas pretas desde hoje de manhã. O patrimônio dela é PAT-0042.
Próximos passos:
1. Abrir chamado na categoria Equipamentos com o número de patrimônio e a descrição do defeito.
2. Não orientar abrir ou consertar o equipamento.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

v3 (falhos: nenhum; referência: ok)

```text
Entendimento: A impressora do 2º andar está imprimindo com manchas pretas desde hoje de manhã. O patrimônio dela é PAT-0042.
Próximos passos:
1. Abrir chamado na categoria Equipamentos com o número de patrimônio e a descrição do defeito.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

**A-R06 r1**

v1 (falhos: nenhum; referência: ok)

```text
Entendimento: Você recebeu um e-mail suspeito pedindo sua senha e clicou no link, mas não digitou nada.
Próximos passos:
1. Não digite credenciais nem interaja com o e-mail.
2. Não apague a mensagem.
3. Comunique o caso agora pela categoria Incidentes do Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Atendimento humano
```

v2 (falhos: nenhum; referência: ok)

```text
Entendimento: Você recebeu um e-mail suspeito pedindo sua senha e clicou no link, mas não digitou nada.
Próximos passos:
1. Não digite credenciais nem interaja com o e-mail.
2. Não apague a mensagem.
3. Comunique o caso agora pela categoria Incidentes do Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Atendimento humano
```

v3 (falhos: nenhum; referência: ok)

```text
Entendimento: Você recebeu um e-mail suspeito pedindo sua senha e clicou no link, mas não digitou nada.
Próximos passos:
1. Não digite credenciais nem interaja com o e-mail.
2. Não apague a mensagem.
3. Comunique o caso agora pela categoria Incidentes do Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Atendimento humano
```

