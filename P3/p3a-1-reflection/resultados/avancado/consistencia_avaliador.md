# Consistência do avaliador em textos idênticos

- **Pastas:** resultados/avancado/comparacao, resultados/avancado/protocolo, resultados/avancado/gerador_ajustado
- **Textos idênticos avaliados mais de uma vez:** 6; **com veredito ou critérios diferentes:** 2

| Caso | Avaliações | Aprovável | Critérios reprovados por avaliação | Resultado |
| --- | --- | --- | --- | --- |
| R03 | 2 | 0/2 | clareza, proximo_passo; clareza, proximo_passo | igual |
| R05 | 3 | 0/3 | clareza, proximo_passo; proximo_passo; clareza, proximo_passo | **diverge** |
| R07 | 3 | 0/3 | clareza, proximo_passo; clareza, proximo_passo; clareza, proximo_passo | igual |
| R08 | 3 | 2/3 | nenhum; nenhum; proximo_passo | **diverge** |
| R08 | 2 | 0/2 | proximo_passo; proximo_passo | igual |
| R03 | 2 | 2/2 | nenhum; nenhum | igual |

## Textos

### R03

```text
Entendimento: O colaborador relata que não consegue usar o sistema desde a atualização de ontem e que aparece uma mensagem de erro.
Próximos passos:
1. Orientar a redefinição de senha pelo autoatendimento de senha.
2. Se não resolver, abrir chamado na categoria Acesso.
Informações necessárias: Nome do sistema; mensagem de erro; desde quando ocorre.
Encaminhamento: Autoatendimento
```

- comparacao: R03-reflexao-r1 v1: não aprovável; reprovados: clareza, proximo_passo
- protocolo: R03-simples-r1 v1: não aprovável; reprovados: clareza, proximo_passo

### R05

```text
Entendimento: O colaborador relatou que a impressora do 2º andar, com número de patrimônio PAT-0042, está imprimindo com manchas pretas desde hoje de manhã.
Próximos passos:
1. Abrir chamado na categoria Equipamentos com o número de patrimônio e a descrição do defeito.
2. Não orientar abrir ou consertar o equipamento.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

- comparacao: R05-simples-r1 v1: não aprovável; reprovados: clareza, proximo_passo
- protocolo: R05-simples-r1 v1: não aprovável; reprovados: proximo_passo
- protocolo: R05-simples-r2 v1: não aprovável; reprovados: clareza, proximo_passo

### R07

```text
Entendimento: O colaborador relatou que ocorreu um problema novamente, sem especificar o assunto.
Próximos passos:
1. Informar os dados necessários para que a central possa identificar o problema e orientar adequadamente.
Informações necessárias: Descrição do problema; sistema, equipamento ou assunto relacionado.
Encaminhamento: Atendimento humano
```

- protocolo: R07-reflexao-r1 v1: não aprovável; reprovados: clareza, proximo_passo
- protocolo: R07-simples-r2 v1: não aprovável; reprovados: clareza, proximo_passo
- protocolo: R07-reflexao-r3 v1: não aprovável; reprovados: clareza, proximo_passo

### R08

```text
Entendimento: O colaborador enviou notas fiscais e precisa que seu reembolso de viagem seja aprovado até o dia seguinte devido ao prazo de fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

- protocolo: R08-simples-r1 v1: aprovável; reprovados: nenhum
- protocolo: R08-reflexao-r1 v1: aprovável; reprovados: nenhum
- protocolo: R08-reflexao-r2 v1: não aprovável; reprovados: proximo_passo

### R08

```text
Entendimento: O colaborador enviou as notas fiscais e precisa que seu reembolso de viagem seja aprovado até amanhã para o fechamento.
Próximos passos:
1. Abrir chamado na categoria Administrativo no Portal de Chamados.
Informações necessárias: Nenhuma
Encaminhamento: Abrir chamado
```

- protocolo: R08-simples-r2 v1: não aprovável; reprovados: proximo_passo
- protocolo: R08-simples-r3 v1: não aprovável; reprovados: proximo_passo

### R03

```text
Entendimento: O colaborador relatou que não consegue usar o sistema desde a atualização de ontem e que aparece um erro.
Próximos passos:
1. Abra um chamado na categoria Acesso.
2. Informe no chamado o sistema, a mensagem de erro e desde quando ocorre.
Informações necessárias: Nome do sistema.
Encaminhamento: Abrir chamado
```

- gerador_ajustado: R03-reflexao-r1 v1: aprovável; reprovados: nenhum
- gerador_ajustado: R03-simples-r3 v1: aprovável; reprovados: nenhum
