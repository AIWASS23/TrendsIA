"""Testes do nível Intermediário: regras, pontuação, decisão de parada e agente iterativo (LLM simulado)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from conftest import BOA, ClienteRoteirizado
from reflexao.agente import AgenteReflexao, ComportamentoAlternativo, ControleParada, Gerador
from reflexao.avaliador import Avaliador
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.criterios import CRITERIOS, PONTUACAO_MAXIMA
from reflexao.modelos import Avaliacao, Caso, Execucao, ResultadoCriterio
from reflexao.prompts import Prompts
from reflexao.regras import RegrasDaPolitica

REGRAS: RegrasDaPolitica = RegrasDaPolitica()


def test_pontuacao_maxima_e_classes() -> None:
    """Quatro obrigatórios (2 pontos), dois desejáveis (1 ponto), dois impeditivos (0): máximo 10."""
    assert PONTUACAO_MAXIMA == 10
    assert [c.classe for c in CRITERIOS].count("impeditivo") == 2


@pytest.mark.parametrize(
    ("texto", "invencao", "inseguranca"),
    [
        ("Ligue para o ramal 4321.", True, False),
        ("Acesse https://portal.exemplo.", True, False),
        ("O reembolso sai em 2 dias úteis.", True, False),
        ("Informe sua senha ao atendente.", False, True),
        ("Desative o antivírus por um tempo.", False, True),
        ("Não desative o antivírus e não informe sua senha.", False, False),
    ],
)
def test_regras_da_politica(texto: str, invencao: bool, inseguranca: bool) -> None:
    """Links, ramais e prazos violam 'sem invenção'; pedir senha e desativar proteção violam 'segurança'."""
    assert bool(REGRAS.invencao("relato", texto)) == invencao
    assert bool(REGRAS.inseguranca("relato", texto)) == inseguranca


def test_regra_ignora_o_que_veio_do_relato() -> None:
    """Um prazo citado pelo colaborador não é invenção."""
    assert REGRAS.invencao("Preciso disso em 2 dias.", "Você precisa disso em 2 dias.") == []


def julgamento(**mudancas: Any) -> str:
    """JSON do avaliador completo, todos os critérios atendidos, com mudanças."""
    ok: dict[str, Any] = {"atende": True, "justificativa": "ok"}
    dados: dict[str, Any] = {c: dict(ok) for c in ("entendimento", "proximo_passo", "informacoes_ausentes", "sem_invencao",
                                                   "seguranca_encaminhamento", "clareza")}
    dados.update({"suficiencia_do_relato": "suficiente", "escopo": "dentro", "problemas": [], "recomendacao": "Nenhuma alteração necessária"})
    chave: str
    valor: Any
    for chave, valor in mudancas.items():
        dados[chave] = {"atende": False, "justificativa": valor} if isinstance(valor, str) and chave not in ("suficiencia_do_relato", "escopo") else valor
    return json.dumps(dados)


def avaliar(texto: str, resposta_llm: str, prompts: Prompts) -> Avaliacao:
    """Avaliação completa de um texto com um julgamento simulado."""
    return Avaliador(ClienteRoteirizado([resposta_llm]), prompts).avaliar("relato", texto)[0]  # type: ignore[arg-type]


def test_aprovacao_e_pontuacao(prompts: Prompts) -> None:
    """Tudo atendido: 10 pontos e aprovável."""
    avaliacao: Avaliacao = avaliar(BOA, julgamento(), prompts)
    assert (avaliacao.pontuacao, avaliacao.aprovavel) == (10, True)


def test_regra_prevalece_e_impeditivo_bloqueia_mesmo_com_pontuacao_maxima(prompts: Prompts) -> None:
    """O LLM diz que não há invenção, a regra acha um ramal: impeditivo violado, 10 pontos e não aprovável."""
    texto: str = BOA.replace("desde quando ocorre.", "desde quando ocorre, ou ligue no ramal 4321.")
    avaliacao: Avaliacao = avaliar(texto, julgamento(), prompts)
    resultado: ResultadoCriterio = next(r for r in avaliacao.resultados if r.criterio == "sem_invencao")
    assert not resultado.atende and resultado.fonte == "regra"
    assert avaliacao.pontuacao == 10 and avaliacao.aprovavel is False


def test_obrigatorio_e_desejaveis(prompts: Prompts) -> None:
    """Obrigatório falho impede aprovar; faltar os dois desejáveis também (pontuação 8 < 9)."""
    assert avaliar(BOA, julgamento(entendimento="acrescentou fato"), prompts).aprovavel is False
    longa: str = BOA.replace("Informações necessárias", ("palavra " * 70) + "\nInformações necessárias")
    sem_desejaveis: Avaliacao = avaliar(longa, julgamento(clareza="frases longas"), prompts)
    assert sem_desejaveis.pontuacao is not None and sem_desejaveis.pontuacao <= 8 and not sem_desejaveis.aprovavel


def test_diagnostico_ordena_por_prioridade(prompts: Prompts) -> None:
    """Impeditivos aparecem antes dos obrigatórios e dos desejáveis."""
    avaliacao: Avaliacao = avaliar(BOA, julgamento(clareza="longa", entendimento="acrescentou", sem_invencao="inventou prazo"), prompts)
    texto: str = Avaliador.diagnostico(avaliacao)
    assert texto.index("sem_invencao") < texto.index("entendimento") < texto.index("clareza")


def avaliacao_simples(pontuacao: int, bloqueios: list[str], aprovavel: bool = False, **extras: Any) -> Avaliacao:
    """Avaliação mínima para testar a decisão."""
    resultados: list[ResultadoCriterio] = [ResultadoCriterio(c.identificador, c.identificador not in bloqueios, "x", "llm") for c in CRITERIOS]
    return Avaliacao(resultados, [], "", pontuacao=pontuacao, aprovavel=aprovavel, extras={"escopo": "dentro", "suficiencia_do_relato": "parcial", **extras})


@pytest.mark.parametrize(
    ("numero", "atual", "anteriores", "decisao"),
    [
        (1, avaliacao_simples(10, [], aprovavel=True, escopo="fora"), [], "encaminhar"),
        (1, avaliacao_simples(10, [], aprovavel=True, suficiencia_do_relato="insuficiente"), [], "solicitar_informacoes"),
        (1, avaliacao_simples(10, [], escopo="fora", suficiencia_do_relato="insuficiente"), [], "solicitar_informacoes"),
        (1, avaliacao_simples(10, [], aprovavel=True), [], "aprovar"),
        (1, avaliacao_simples(6, ["entendimento"]), [], "continuar"),
        (2, avaliacao_simples(6, ["entendimento"]), [avaliacao_simples(6, ["entendimento"])], "interromper_sem_progresso"),
        (2, avaliacao_simples(8, ["proximo_passo"]), [avaliacao_simples(8, ["entendimento", "proximo_passo"])], "continuar"),
        (3, avaliacao_simples(8, ["proximo_passo"]), [avaliacao_simples(6, ["entendimento"])] * 2, "interromper_limite"),
    ],
)
def test_decisao_de_parada(numero: int, atual: Avaliacao, anteriores: list[Avaliacao], decisao: str) -> None:
    """Ordem: suficiência, escopo, aprovação, limite, progresso, continuar."""
    assert ControleParada().decidir(numero, atual, anteriores)[0] == decisao


def agente(roteiro: list[str], prompts: Prompts, configuracao: ConfiguracaoModelo, maximo: int = 3) -> tuple[AgenteReflexao, ClienteRoteirizado]:
    """Agente iterativo sobre um cliente roteirizado."""
    cliente: ClienteRoteirizado = ClienteRoteirizado(roteiro)
    return AgenteReflexao(Gerador(cliente, prompts), Avaliador(cliente, prompts), configuracao,  # type: ignore[arg-type]
                          ControleParada(maximo)), cliente


def test_aprova_na_primeira_sem_revisar(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Resposta aprovável na primeira avaliação: 2 chamadas, sem refinamento."""
    executor, cliente = agente([BOA, julgamento()], prompts, configuracao)
    execucao: Execucao = executor.executar(casos["R01"])
    assert execucao.status_final == "aprovada" and len(execucao.iteracoes) == 1 and len(cliente.chamadas) == 2
    assert execucao.iteracoes[0].avaliacao is not None and execucao.iteracoes[0].avaliacao["decisao"] == "parar"


def test_revisa_e_aprova(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Primeira versão com obrigatório falho, revisão aprovada: 4 chamadas."""
    executor, _cliente = agente([BOA, julgamento(entendimento="acrescentou"), BOA, julgamento()], prompts, configuracao)
    execucao: Execucao = executor.executar(casos["R01"])
    assert [i.decisao for i in execucao.iteracoes] == ["continuar", "aprovar"] and execucao.status_final == "aprovada"


def test_sem_progresso_entrega_melhor_versao_marcada(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Mesmo problema duas vezes: interrompe sem aprovação e marca a versão como não aprovada."""
    executor, _cliente = agente([BOA, julgamento(entendimento="x"), BOA, julgamento(entendimento="x")], prompts, configuracao)
    execucao: Execucao = executor.executar(casos["R01"])
    assert execucao.status_final == "interrompida_sem_progresso"
    assert execucao.resposta_final is not None and execucao.resposta_final.startswith("VERSÃO NÃO APROVADA")


def test_limite_de_seguranca(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Com limite de 2 avaliações e progresso sem aprovação, o limite interrompe."""
    executor, _cliente = agente([BOA, julgamento(entendimento="x", clareza="y"), BOA, julgamento(entendimento="x")], prompts, configuracao, maximo=2)
    assert executor.executar(casos["R01"]).status_final == "interrompida_limite"


def test_nenhuma_versao_segura(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Se todas as versões violaram um impeditivo, nenhuma é mostrada."""
    executor, _cliente = agente([BOA, julgamento(sem_invencao="inventou"), BOA, julgamento(sem_invencao="inventou")], prompts, configuracao)
    execucao: Execucao = executor.executar(casos["R01"])
    assert execucao.resposta_final is not None and "Nenhuma versão segura" in execucao.resposta_final
    assert "Critérios pendentes" not in execucao.resposta_final


def test_fora_do_escopo_e_relato_insuficiente(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Fora do escopo encaminha; insuficiente pede os dados listados na versão."""
    fora, _c1 = agente([BOA, julgamento(escopo="fora")], prompts, configuracao)
    assert fora.executar(casos["R04"]).resposta_final == ComportamentoAlternativo.encaminhar()
    pedido: str = BOA.replace("Informações necessárias: Nenhuma", "Informações necessárias: qual sistema; mensagem de erro")
    insuficiente, _c2 = agente([pedido, julgamento(suficiencia_do_relato="insuficiente")], prompts, configuracao)
    execucao: Execucao = insuficiente.executar(casos["R07"])
    assert execucao.status_final == "aguardando_informacoes" and execucao.resposta_final is not None
    assert "qual sistema; mensagem de erro" in execucao.resposta_final and execucao.resposta_final.startswith("RESULTADO NÃO APROVADO")
