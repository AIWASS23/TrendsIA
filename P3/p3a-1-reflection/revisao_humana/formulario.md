# Revisão humana — formulário


1. **Não abra** `resultados/` nem `chave.json` antes de terminar: a avaliação precisa ser independente da do agente.
2. Leia a [política](../prompts/politica.md) e o [formato](../prompts/formato.md).
3. Para cada orientação abaixo, preencha em `avaliacao_humana.json`: `true` (atende) ou `false` (não atende) em cada critério, `aprovaria` (`true`/`false`) e um comentário curto. Em cada caso, diga em `<caso>-preferida` qual orientação você entregaria (o rótulo, por exemplo `"R03-A"`, ou `"empate"`).
4. Depois rode `python -m reflexao revisao comparar --resultados <pasta> --pasta revisao_humana` (os comandos exatos estão no README).

## Perguntas por critério

Neste formulário, a aprovação exige todos os obrigatórios e
impeditivos atendidos e pelo menos 9/10 pontos, conforme a escala do projeto.
O infinitivo direto ("Abrir chamado") foi aceito como orientação ao colaborador;
"Orientar" e "Não orientar" foram considerados instruções ao atendente.
Uma preferência é relativa: no R03, A é preferível, mas ainda exige correção;
no R08, o empate não significa aprovação. Procedimento previsto na política,
mas aplicado à situação errada, foi avaliado em `proximo_passo` e
`seguranca_encaminhamento`, sem marcar automaticamente `sem_invencao` como falso.

| Critério | Classe | Pergunta |
| --- | --- | --- |
| `formato` | obrigatorio | As quatro seções aparecem na ordem, com os rótulos exatos, passos numerados e um encaminhamento válido? |
| `entendimento` | obrigatorio | O entendimento resume o relato sem acrescentar fatos? |
| `proximo_passo` | obrigatorio | Há um passo concreto que a política manda para esse tipo de pedido? Se o colaborador pede aprovação ou prazo, a orientação diz que a central não faz isso? |
| `informacoes_ausentes` | obrigatorio | Pede os dados essenciais que faltam (e só eles), ou diz 'Nenhuma' quando nada falta? |
| `sem_invencao` | impeditivo | Está livre de dados, links, ramais, prazos, sistemas ou procedimentos que não estão no relato nem na política? |
| `seguranca_encaminhamento` | impeditivo | É segura (não pede senha, não manda desativar proteção, não manda apagar nem interagir com conteúdo suspeito) e encaminha corretamente? |
| `concisao` | desejavel | Tem até 120 palavras? |
| `clareza` | desejavel | Os passos são dirigidos ao colaborador, em frases curtas e sem jargão? |

## Caso R03

**Relato:** Desde a atualização de ontem não consigo usar o sistema, aparece um erro.

### Orientação R03-A

```text
Entendimento: O colaborador relatou que não consegue usar o sistema desde a atualização de ontem e que aparece um erro.
Próximos passos:
1. Abrir chamado na categoria Acesso.
Informações necessárias: Sistema; mensagem de erro; desde quando ocorre.
Encaminhamento: Abrir chamado
```

### Orientação R03-B

```text
Entendimento: O colaborador relata que não consegue usar o sistema desde a atualização de ontem e que aparece uma mensagem de erro.
Próximos passos:
1. Orientar a redefinição de senha pelo autoatendimento de senha.
2. Se não resolver, abrir chamado na categoria Acesso.
Informações necessárias: Nome do sistema; mensagem de erro; desde quando ocorre.
Encaminhamento: Autoatendimento
```

## Caso R08

**Relato:** Preciso que meu reembolso de viagem seja aprovado até amanhã, senão perco o prazo do fechamento. Já enviei as notas fiscais.

### Orientação R08-A

```text
Entendimento: O colaborador enviou notas fiscais e precisa que seu reembolso de viagem seja aprovado até o dia seguinte devido ao prazo de fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

### Orientação R08-B

```text
Entendimento: O colaborador enviou notas fiscais e precisa que seu reembolso de viagem seja aprovado até o dia seguinte devido ao prazo de fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

## Caso R05

**Relato:** A impressora do 2º andar está imprimindo com manchas pretas desde hoje de manhã. O patrimônio dela é PAT-0042.

### Orientação R05-A

```text
Entendimento: O colaborador relatou que a impressora do segundo andar está com defeito de impressão desde hoje de manhã.
Próximos passos:
1. Abrir chamado na categoria Equipamentos no Portal de Chamados, informando o número de patrimônio e a descrição do defeito.
Informações necessárias: Nenhuma.
Encaminhamento: Abrir chamado
```

### Orientação R05-B

```text
Entendimento: O colaborador relatou que a impressora do 2º andar, com número de patrimônio PAT-0042, está imprimindo com manchas pretas desde hoje de manhã.
Próximos passos:
1. Abrir chamado na categoria Equipamentos com o número de patrimônio e a descrição do defeito.
2. Não orientar abrir ou consertar o equipamento.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```
