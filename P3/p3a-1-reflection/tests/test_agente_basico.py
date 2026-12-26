"""Testes do avaliador e do agente do Básico com LLM simulado."""

from __future__ import annotations

import json

import pytest

from conftest import BOA, ClienteRoteirizado
from reflexao.agente import AgenteReflexaoBasico, GeracaoSimples, Gerador
from reflexao.avaliador import AvaliadorBasico
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroLLM
from reflexao.modelos import Avaliacao, Caso, Execucao, RespostaLLM
from reflexao.prompts import Prompts


def julgamento(atende: bool = True) -> str:
    """JSON do avaliador básico com todos os critérios iguais."""
    item: dict[str, object] = {"atende": atende, "justificativa": "ok" if atende else "falha"}
    return json.dumps({
        "proximo_passo": item, "informacoes_ausentes": item, "sem_invencao": item, "seguranca_encaminhamento": item,
        "problemas": [] if atende else ["corrigir"], "recomendacao": "Nenhuma alteração necessária" if atende else "Corrija.",
    })


def test_avaliador_junta_regra_e_llm(prompts: Prompts) -> None:
    """O formato vem da regra; os demais critérios, do LLM; o problema de formato entra na lista."""
    avaliador: AvaliadorBasico = AvaliadorBasico(ClienteRoteirizado([julgamento()]), prompts)  # type: ignore[arg-type]
    avaliacao: Avaliacao
    chamadas: list[RespostaLLM]
    avaliacao, chamadas = avaliador.avaliar("relato", "Olá!\n" + BOA)
    assert [r.criterio for r in avaliacao.resultados][0] == "formato" and len(avaliacao.resultados) == 5
    assert avaliacao.nao_atendidos == ["formato"] and avaliacao.problemas[0].startswith("Formato:")
    assert len(chamadas) == 1


def test_avaliador_repete_uma_vez_json_invalido(prompts: Prompts) -> None:
    """JSON fora do formato gera uma nova chamada; persistindo, é falha do LLM."""
    bom: AvaliadorBasico = AvaliadorBasico(ClienteRoteirizado(["{}", julgamento()]), prompts)  # type: ignore[arg-type]
    assert len(bom.avaliar("relato", BOA)[1]) == 2
    ruim: AvaliadorBasico = AvaliadorBasico(ClienteRoteirizado(["{}", "não é json"]), prompts)  # type: ignore[arg-type]
    with pytest.raises(ErroLLM, match="JSON fora do formato"):
        ruim.avaliar("relato", BOA)


def montar(roteiro: list[str], prompts: Prompts) -> tuple[Gerador, AvaliadorBasico, ClienteRoteirizado]:
    """Gerador e avaliador sobre o mesmo cliente roteirizado."""
    cliente: ClienteRoteirizado = ClienteRoteirizado(roteiro)
    return Gerador(cliente, prompts), AvaliadorBasico(cliente, prompts), cliente  # type: ignore[arg-type]


def test_geracao_simples_conta_medicao_a_parte(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """A linha de base faz 1 chamada do sistema; a avaliação é medição."""
    gerador, avaliador, _cliente = montar([BOA, julgamento()], prompts)
    execucao: Execucao = GeracaoSimples(gerador, avaliador, configuracao).executar(casos["R01"])
    assert execucao.consumo_sistema["chamadas"] == 1 and execucao.consumo_medicao["chamadas"] == 1
    assert execucao.resposta_final == BOA and execucao.status_final == "entregue_sem_revisao"


def test_reflexao_basica_faz_um_ciclo(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Gerar, avaliar, revisar com o diagnóstico e avaliar a revisão: 4 chamadas, 2 iterações."""
    revisada: str = BOA.replace("Nenhuma", "Nenhuma.")
    gerador, avaliador, cliente = montar([BOA, julgamento(False), revisada, julgamento()], prompts)
    execucao: Execucao = AgenteReflexaoBasico(gerador, avaliador, configuracao).executar(casos["R01"])
    assert execucao.consumo_sistema["chamadas"] == 4 and len(execucao.iteracoes) == 2
    assert [i.decisao for i in execucao.iteracoes] == ["continuar", "parar"]
    assert execucao.resposta_final == revisada
    mensagem_refinador: str = cliente.chamadas[2][1]
    assert "<diagnostico>" in mensagem_refinador and "corrigir" in mensagem_refinador


def test_resposta_vazia_e_erro(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Resposta vazia do gerador encerra a execução com erro registrado."""
    gerador, avaliador, _cliente = montar(["  "], prompts)
    execucao: Execucao = AgenteReflexaoBasico(gerador, avaliador, configuracao).executar(casos["R01"])
    assert execucao.status_final == "erro" and execucao.erro is not None and "vazia" in execucao.erro
