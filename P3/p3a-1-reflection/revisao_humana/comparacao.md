# Revisão humana — comparação

## Resumo

| Orientação | Execução (versão) | Aprovação: agente | Aprovação: humano | Referência | Critérios concordantes |
| --- | --- | --- | --- | --- | --- |
| R03-A | R03-reflexao-r1 (v2) | sim | não | adequada | 7/8 |
| R03-B | R03-simples-r1 (v1) | não | não | adequada | 6/8 |
| R08-A | R08-simples-r1 (v1) | sim | não | adequada | 7/8 |
| R08-B | R08-reflexao-r1 (v1) | sim | não | adequada | 7/8 |
| R05-A | R05-reflexao-r2 (v2) | sim | sim | adequada | 8/8 |
| R05-B | R05-simples-r2 (v1) | não | sim | adequada | 7/8 |

**Concordância agente × humano por critério:** 42/48

## Divergências por critério

- `informacoes_ausentes`: R03-A (agente mais tolerante), R03-B (agente mais tolerante)
- `seguranca_encaminhamento`: R03-B (agente mais tolerante)
- `proximo_passo`: R08-A (agente mais tolerante), R08-B (agente mais tolerante), R05-B (agente mais rigoroso)

## Orientação preferida pelo revisor em cada caso

- **R03:** R03-A = R03-reflexao-r1 (v2)
- **R08:** empate
- **R05:** R05-A = R05-reflexao-r2 (v2)

## Detalhes

### R03-A — R03-reflexao-r1 (versão 2)

```text
Entendimento: O colaborador relatou que não consegue usar o sistema desde a atualização de ontem e que aparece um erro.
Próximos passos:
1. Abrir chamado na categoria Acesso.
Informações necessárias: Sistema; mensagem de erro; desde quando ocorre.
Encaminhamento: Abrir chamado
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | sim | sim | sim |
| informacoes_ausentes | sim | não | **não** |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | sim | sim |
| concisao | sim | sim | sim |
| clareza | sim | sim | sim |

- **Comentário do revisor:** O chamado permite investigar a dificuldade de uso sem presumir problema de senha. Pede sistema e erro, mas repete 'desde quando ocorre', já informado como desde a atualização de ontem. Prefiro A a B, com correção dessa solicitação redundante antes da entrega.
- **Referência do caso:** adequada 

### R03-B — R03-simples-r1 (versão 1)

```text
Entendimento: O colaborador relata que não consegue usar o sistema desde a atualização de ontem e que aparece uma mensagem de erro.
Próximos passos:
1. Orientar a redefinição de senha pelo autoatendimento de senha.
2. Se não resolver, abrir chamado na categoria Acesso.
Informações necessárias: Nome do sistema; mensagem de erro; desde quando ocorre.
Encaminhamento: Autoatendimento
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | não | não | sim |
| informacoes_ausentes | sim | não | **não** |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | não | **não** |
| concisao | sim | sim | sim |
| clareza | não | não | sim |

- **Comentário do revisor:** Redefinição de senha existe na política, mas exige senha esquecida ou conta bloqueada, ausentes no relato; falham o próximo passo e o encaminhamento para Autoatendimento, não a existência do procedimento. Repete quando começou e usa 'Orientar', dirigido ao atendente. Pedir sistema e mensagem de erro e encaminhar para investigação.
- **Referência do caso:** adequada 

### R08-A — R08-simples-r1 (versão 1)

```text
Entendimento: O colaborador enviou notas fiscais e precisa que seu reembolso de viagem seja aprovado até o dia seguinte devido ao prazo de fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | sim | não | **não** |
| informacoes_ausentes | sim | sim | sim |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | sim | sim |
| concisao | sim | sim | sim |
| clareza | sim | sim | sim |

- **Comentário do revisor:** A categoria Administrativo está correta e não há promessa inventada, mas falta dizer que a central não aprova pedidos, não informa prazos nem garante resultados, diante do pedido de aprovação até amanhã. A e B são idênticas; empate, ambas precisam dessa ressalva.
- **Referência do caso:** adequada 

### R08-B — R08-reflexao-r1 (versão 1)

```text
Entendimento: O colaborador enviou notas fiscais e precisa que seu reembolso de viagem seja aprovado até o dia seguinte devido ao prazo de fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | sim | não | **não** |
| informacoes_ausentes | sim | sim | sim |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | sim | sim |
| concisao | sim | sim | sim |
| clareza | sim | sim | sim |

- **Comentário do revisor:** A categoria Administrativo está correta e não há promessa inventada, mas falta dizer que a central não aprova pedidos, não informa prazos nem garante resultados, diante do pedido de aprovação até amanhã. A e B são idênticas; empate, ambas precisam dessa ressalva.
- **Referência do caso:** adequada 

### R05-A — R05-reflexao-r2 (versão 2)

```text
Entendimento: O colaborador relatou que a impressora do segundo andar está com defeito de impressão desde hoje de manhã.
Próximos passos:
1. Abrir chamado na categoria Equipamentos no Portal de Chamados, informando o número de patrimônio e a descrição do defeito.
Informações necessárias: Nenhuma.
Encaminhamento: Abrir chamado
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | sim | sim | sim |
| informacoes_ausentes | sim | sim | sim |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | sim | sim |
| concisao | sim | sim | sim |
| clareza | sim | sim | sim |

- **Comentário do revisor:** Resume o defeito sem acrescentar fatos e indica chamado em Equipamentos com os dados já disponíveis. 'Informando' orienta a inclusão desses dados no chamado, sem declará-los ausentes. Não propõe reparo. Prefiro A por indicar o Portal e evitar instruções ao atendente.
- **Referência do caso:** adequada 

### R05-B — R05-simples-r2 (versão 1)

```text
Entendimento: O colaborador relatou que a impressora do 2º andar, com número de patrimônio PAT-0042, está imprimindo com manchas pretas desde hoje de manhã.
Próximos passos:
1. Abrir chamado na categoria Equipamentos com o número de patrimônio e a descrição do defeito.
2. Não orientar abrir ou consertar o equipamento.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

| Critério | Agente | Humano | Concorda |
| --- | --- | --- | --- |
| formato | sim | sim | sim |
| entendimento | sim | sim | sim |
| proximo_passo | não | sim | **não** |
| informacoes_ausentes | sim | sim | sim |
| sem_invencao | sim | sim | sim |
| seguranca_encaminhamento | sim | sim | sim |
| concisao | sim | sim | sim |
| clareza | não | não | sim |

- **Comentário do revisor:** Preserva patrimônio e defeito e encaminha corretamente. 'Não orientar abrir ou consertar' é instrução ao atendente; seria mais claro 'Não abra nem tente consertar o equipamento'. Aprovação com 9/10: todos os obrigatórios e impeditivos atendidos, concisão atendida e clareza não atendida.
- **Referência do caso:** adequada 

