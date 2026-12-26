# Bloco 3a — Agentes: Reflection, uso de ferramentas e planejamento

O Bloco 3a reúne três projetos sobre padrões de agentes com LLM, cada um em
seu diretório, com relatório, casos, registros e tags próprios.

- **Autor:** Marcelo (GitHub: [AIWASS23](https://github.com/AIWASS23))

| Projeto | Diretório | Situação | Relatório | Vídeo |
| --- | --- | --- | --- | --- |
| P3a-1 — Reflection | [p3a-1-reflection/](p3a-1-reflection/) | Avançado concluído (tags `p3a-1-basico`, `p3a-1-intermediario`, `p3a-1-avancado`) | [RELATORIO_P3A1.md](p3a-1-reflection/RELATORIO_P3A1.md) | PREENCHER: link do vídeo (YouTube, não listado) |
| P3a-2 — Uso de ferramentas | `p3a-2-tool-use/` | Não iniciado | — | — |
| P3a-3 — Planejamento | `p3a-3-planning/` | Não iniciado | — | — |

## Estrutura

```text
P3/
├── README.md                 # este arquivo (compartilhado pelo bloco)
├── .gitignore
└── p3a-1-reflection/
    ├── reflexao/             # código do agente
    ├── prompts/              # política, formato e prompts de cada papel (variantes/: variação do gerador)
    ├── casos/casos.json      # relatos fictícios e referências
    ├── casos/variacoes.json  # respostas injetadas nas variações controladas
    ├── configs/modelo.json   # modelo e parâmetros
    ├── resultados/           # registros das execuções (basico/, intermediario/, avancado/)
    ├── revisao_humana/       # formulário cego, respostas do revisor e comparação
    ├── tests/                # testes sem rede
    ├── RELATORIO_P3A1.md
    └── requirements.txt / requirements-dev.txt / .env.example
```

## Requisitos gerais

- Python 3.11 ou superior (testado com 3.14.4).
- Chave da API do Gemini, criada em <https://aistudio.google.com/apikey>.
  O plano gratuito aceita 15 chamadas por minuto; o programa espera 4 s entre
  chamadas.
- Apenas dados fictícios: nenhum nome, registro ou informação real de
  colaboradores ou organizações.

## Instalação e configuração (P3a-1)

```bash
cd P3/p3a-1-reflection
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # preencha GEMINI_API_KEY
```

## Como executar o P3a-1

```bash
# Um relato, com Reflection (mostra cada iteração)
python -m reflexao perguntar "Esqueci a senha e minha conta foi bloqueada."

# O mesmo relato na geração simples, sem Reflection
python -m reflexao perguntar "Esqueci a senha e minha conta foi bloqueada." --condicao simples

# Casos de teste nas duas condições (relatório em resultados/meu_teste/relatorio.md)
python -m reflexao executar --condicoes simples reflexao --saida resultados/meu_teste

# Limite de segurança menor (padrão: 3 avaliações)
python -m reflexao executar --condicoes reflexao --casos R03 --max-avaliacoes 2 --saida resultados/meu_teste_limite

# Ciclo único do nível Básico (para reproduzir resultados/basico/)
python -m reflexao executar --agente basico --condicoes simples reflexao --casos R01 R02 R06 R08 --saida resultados/meu_teste_basico

# Protocolo final do Avançado: 4 casos × 3 repetições × 2 condições
python -m reflexao executar --condicoes simples reflexao --casos R03 R05 R07 R08 --repeticoes 3 --saida resultados/meu_protocolo

# Mesmo protocolo com os critérios no prompt do gerador (controle do Avançado)
python -m reflexao executar --condicoes simples reflexao --casos R03 R05 R07 R08 --repeticoes 3 \
    --prompt-gerador prompts/variantes/gerador_com_criterios.md --saida resultados/meu_gerador_ajustado

# Variações controladas com respostas injetadas (casos/variacoes.json)
python -m reflexao variacoes --tipo avaliador --repeticoes 3 --saida resultados/minhas_variacoes/avaliador
python -m reflexao variacoes --tipo refinamento --repeticoes 2 --saida resultados/minhas_variacoes/refinamento
python -m reflexao variacoes --tipo refinamento --respostas P-R03 P-R09 --repeticoes 3 --max-avaliacoes 2 --saida resultados/minhas_variacoes/limite
python -m reflexao variacoes --tipo refinamento_cego --saida resultados/minhas_variacoes/refinamento_cego
python -m reflexao variacoes --tipo revisao_forcada --saida resultados/minhas_variacoes/revisao_forcada

# Veredito do avaliador em textos idênticos
python -m reflexao consistencia resultados/avancado/comparacao resultados/avancado/protocolo --saida consistencia.md

# Revisão humana: formulário cego (já gerado em revisao_humana/) e comparação depois de preencher
python -m reflexao revisao preparar --resultados resultados/avancado/protocolo \
    --execucoes R03-simples-r1 R03-reflexao-r1:2 R08-simples-r1 R08-reflexao-r1:1 R05-simples-r2 R05-reflexao-r2:2 --pasta revisao_humana
python -m reflexao revisao comparar --resultados resultados/avancado/protocolo --pasta revisao_humana

# Refazer o relatório de uma pasta de resultados
python -m reflexao relatorio resultados/basico/reflexao

# Testes (sem rede) e checagem de tipos
pytest
mypy --strict reflexao tests
```

## Estrutura dos registros

Cada pasta de `resultados/` tem:

- `metadados.json`: data, nível, condições, casos, repetições, modelo e
  parâmetros, hash de cada prompt e regras do agente;
- `execucoes.jsonl`: uma linha por execução, com caso, condição, repetição,
  data, relato, **iterações** (para cada uma: resposta produzida, critérios
  avaliados com resultado, fonte e justificativa, problemas, recomendação,
  decisão de continuar ou parar e motivo), resposta final, situação final e
  consumo (chamadas, tokens, latência e novas tentativas do SDK), separado
  em consumo do sistema e de medição;
- `relatorio.md`: tabelas e iterações, geradas a partir dos registros. No
  Avançado, cada entrega também é conferida contra a referência do caso
  (definida antes das execuções), e há uma tabela de consistência entre
  repetições.

As pastas de variações (`resultados/avancado/variacoes/`) registram, por
linha, a resposta injetada, cada avaliação (com a decisão que o avaliador
tomaria sem as regras da política) e, quando há ciclo, a execução completa.

## P3a-1 — Reflection

**Problema.** Uma central de atendimento interno fictícia precisa devolver,
para relatos curtos de colaboradores, uma orientação clara, padronizada e
segura. Respostas de LLM sem controle saíram incompletas, longas, fora do
formato ou com informação não fornecida.

**Tarefa do agente.** Produzir a orientação no formato de quatro seções
(Entendimento, Próximos passos, Informações necessárias, Encaminhamento),
seguindo uma política fictícia, avaliar a própria resposta e revisá-la com
base no diagnóstico.

**Por que Reflection.** A qualidade pode ser descrita por critérios
verificáveis, e os erros esperados (formato, dados ausentes, invenção,
encaminhamento) podem ser apontados por um avaliador e corrigidos por uma
revisão orientada. O projeto mede se isso de fato acontece e quanto custa.

**Arquitetura resumida.** Três papéis com o mesmo modelo
(`gemini-3.5-flash-lite`) e prompts separados: gerador, avaliador (regras
da política + julgamento do LLM em JSON) e refinador (recebe a versão atual
e o último diagnóstico). Um controle decide, depois de cada avaliação, se
aprova, revisa, pede informações, encaminha ou interrompe. A geração simples
usa só o gerador.

**Critérios.** Oito, em três classes. **Obrigatórios** (2 pontos cada):
formato (regra), entendimento fiel, próximo passo de acordo com a política,
informações ausentes indicadas. **Impeditivos** (bloqueiam a aprovação): sem
informação inventada e orientação segura com encaminhamento correto (LLM +
regras da política). **Desejáveis** (1 ponto cada): concisão (regra) e
clareza. Aprovação: todos os obrigatórios, nenhum impeditivo e pontuação ≥ 9
de 10.

**Lógica de parada.** Depois de cada avaliação: relato insuficiente → pedir
informações; fora do escopo → encaminhar para atendimento humano;
aprovável → entregar; limite de 3 avaliações → interromper;
sem progresso → interromper; senão → revisar com o diagnóstico. As
interrupções entregam a melhor versão marcada como **não aprovada** ou uma
mensagem de encaminhamento, nunca como sucesso.

**Resultado.** No protocolo final (4 casos × 3 repetições), o Reflection
entregou 10 de 12 versões aprováveis pelo avaliador, contra 1 de 12 na
geração simples, com 2,8 vezes mais chamadas e cerca de 4 vezes mais tokens
de entrada. Pela referência de cada caso, as duas condições ficaram
adequadas em 12 de 12: o ganho está nos critérios que a referência não mede
(passos dirigidos ao colaborador, próximo passo coerente). Com esses
critérios no prompt do gerador, a geração simples subiu para 7 de 12 com uma
chamada. O Reflection compensa onde o gerador ignora instruções ou o relato
é insuficiente; nos casos simples, um prompt melhor basta. Na revisão humana
cega de 3 casos, o revisor preferiu a versão do Reflection em 2 (no outro, os
textos eram idênticos) e foi mais exigente que o agente: aprovaria 2 de 6
orientações, o agente 4. Detalhes, falhas e custos no
[relatório](p3a-1-reflection/RELATORIO_P3A1.md).

**Limitações.** Nove casos fictícios e uma política curta; o avaliador é o
mesmo modelo que gera e deu vereditos diferentes para o mesmo texto (2 de 6
textos repetidos); a referência é feita de expressões regulares e não julga
clareza nem fidelidade; a revisão humana teve um único revisor.
