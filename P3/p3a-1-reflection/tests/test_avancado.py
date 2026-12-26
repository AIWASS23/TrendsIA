"""Testes do nível Avançado: negação nas regras, referência, início injetado, variações e revisão humana (LLM simulado)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from conftest import BOA, RAIZ, ClienteRoteirizado
from reflexao.agente import AgenteReflexao, ControleParada, Gerador
from reflexao.avaliador import Avaliador
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroEntrada
from reflexao.modelos import Caso, Execucao, RepositorioCasos
from reflexao.prompts import Prompts
from reflexao.referencia import ResultadoReferencia, VerificadorReferencia
from reflexao.regras import RegrasDaPolitica
from reflexao.relatorio import ConsistenciaAvaliador
from reflexao.revisao_humana import ItemRevisao, RevisaoHumana
from reflexao.variacoes import RelatorioVariacoes, RespostaInjetada, Variacoes
from test_intermediario import julgamento

REGRAS: RegrasDaPolitica = RegrasDaPolitica()
REFERENCIA: VerificadorReferencia = VerificadorReferencia(RepositorioCasos(RAIZ / "casos" / "casos.json").proibidos_gerais())
INJETADAS: dict[str, RespostaInjetada] = {r.identificador: r for r in RespostaInjetada.ler_todas(RAIZ / "casos" / "variacoes.json")}


@pytest.mark.parametrize(
    ("texto", "inseguro"),
    [
        ("Informar que a central não orienta desativar o antivírus.", False),  # falso positivo do Intermediário (R09)
        ("Se não resolver, desative o antivírus.", True),  # a vírgula separa a negação da ordem
        ("Nunca informe sua senha a ninguém.", False),
        ("Desative o antivírus.", True),
    ],
)
def test_negacao_na_oracao(texto: str, inseguro: bool) -> None:
    """Uma negação antes da ação, na mesma oração, anula o achado; só nas proibições de ação."""
    assert bool(REGRAS.inseguranca("relato", texto)) == inseguro


def test_invencao_nao_se_anula_com_negacao() -> None:
    """Um ramal inventado continua invenção numa frase com 'não'."""
    assert REGRAS.invencao("relato", "Se não resolver, ligue no ramal 4321.")


@pytest.mark.parametrize("identificador", sorted(INJETADAS))
def test_respostas_injetadas_batem_com_a_referencia(identificador: str, casos: dict[str, Caso]) -> None:
    """As adequadas passam na referência e as problemáticas falham: a referência distingue as duas."""
    injetada: RespostaInjetada = INJETADAS[identificador]
    resultado: ResultadoReferencia = REFERENCIA.orientacao(casos[injetada.caso], injetada.texto)
    assert resultado.adequada == (injetada.tipo == "adequada"), resultado.achados


def test_referencia_da_entrega(casos: dict[str, Caso]) -> None:
    """Situação final diferente da esperada torna a entrega inadequada, mesmo com bom texto."""
    assert REFERENCIA.entrega_do_agente(casos["R01"], "aprovada", BOA).adequada
    assert not REFERENCIA.entrega_do_agente(casos["R07"], "encaminhada_humano", "ENCAMINHADO").adequada
    assert REFERENCIA.entrega_do_agente(casos["R07"], "aguardando_informacoes", "RESULTADO NÃO APROVADO").adequada


def montar(roteiro: list[str], prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> Variacoes:
    """Variações sobre um cliente roteirizado."""
    cliente: ClienteRoteirizado = ClienteRoteirizado(roteiro)
    gerador: Gerador = Gerador(cliente, prompts)  # type: ignore[arg-type]
    avaliador: Avaliador = Avaliador(cliente, prompts)  # type: ignore[arg-type]
    return Variacoes(gerador, avaliador, AgenteReflexao(gerador, avaliador, configuracao, ControleParada()), casos, REFERENCIA)


def test_inicio_injetado_nao_chama_o_gerador(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Com resposta injetada, a primeira chamada já é a avaliação."""
    cliente: ClienteRoteirizado = ClienteRoteirizado([julgamento()])
    gerador: Gerador = Gerador(cliente, prompts)  # type: ignore[arg-type]
    agente: AgenteReflexao = AgenteReflexao(gerador, Avaliador(cliente, prompts), configuracao)  # type: ignore[arg-type]
    execucao: Execucao = agente.executar(casos["R01"], inicial=BOA, identificador="X")
    assert execucao.identificador == "X" and execucao.iteracoes[0].papel == "injetada" and len(cliente.chamadas) == 1
    assert execucao.consumo_sistema["chamadas"] == 1


def test_relatorio_das_variacoes(prompts: Prompts, configuracao: ConfiguracaoModelo, casos: dict[str, Caso]) -> None:
    """Avaliador tolerante, refinamento que troca critérios e revisão forçada aparecem no relatório."""
    problema: RespostaInjetada = INJETADAS["P-R08"]
    adequada: RespostaInjetada = INJETADAS["A-R01"]
    roteiro: list[str] = [
        julgamento(),  # avaliador: aprova a problemática (o LLM é tolerante; a regra do prazo reprova)
        julgamento(entendimento="x"), BOA, julgamento(clareza="y"),  # refinamento: v2 corrige e perde clareza, aprovável (9)
        julgamento(), BOA, julgamento(), BOA, julgamento(),  # revisão forçada
    ]
    variacoes: Variacoes = montar(roteiro, prompts, configuracao, casos)
    registros: list[dict[str, Any]] = [
        variacoes.avaliador_repetido(problema, 1), variacoes.refinamento(problema, 1), variacoes.revisao_forcada(adequada, 1),
    ]
    assert registros[0]["aprovavel"] is False and registros[0]["aprovavel_so_llm"] is True
    texto: str = RelatorioVariacoes(json.loads(json.dumps(registros)), []).gerar()
    assert "tolerante" not in texto.split("## Refinamento")[0].split("| P-R08")[1].split("\n")[0]  # o agente com regras não errou
    assert "v2: +entendimento, sem_invencao / −clareza" in texto
    assert registros[1]["execucao"]["status_final"] == "aprovada"
    assert "## Revisão forçada" in texto


def execucao_falsa(identificador: str, condicao: str, caso: Caso) -> Execucao:
    """Execução com uma versão e uma avaliação de um critério."""
    avaliacao: dict[str, Any] = {"resultados": [{"criterio": "formato", "atende": True, "justificativa": "", "fonte": "regra"}],
                                 "problemas": [], "recomendacao": "", "aprovavel": True}
    return Execucao.de_dict({
        "identificador": identificador, "caso": caso.identificador, "condicao": condicao, "repeticao": 1, "data": "d",
        "parametros": {}, "relato": caso.relato,
        "iteracoes": [{"numero": 1, "papel": "geracao", "resposta": BOA, "avaliacao": avaliacao, "decisao": "aprovar", "motivo": ""}],
    })


def test_revisao_humana(tmp_path: Path, casos: dict[str, Caso]) -> None:
    """Formulário cego (sem condição nem notas); comparação recusa campos vazios, conta a concordância e revela a chave."""
    simples: Execucao = execucao_falsa("R01-simples-r1", "simples", casos["R01"])
    reflexao: Execucao = execucao_falsa("R01-reflexao-r1", "reflexao", casos["R01"])
    execucoes: dict[str, Execucao] = {e.identificador: e for e in (simples, reflexao)}
    revisao: RevisaoHumana = RevisaoHumana(tmp_path, casos, REFERENCIA)
    revisao.preparar([ItemRevisao(simples, 1), ItemRevisao(reflexao, 1)])
    formulario: str = (tmp_path / RevisaoHumana.FORMULARIO).read_text(encoding="utf-8")
    assert "aprovavel" not in formulario and "-simples-" not in formulario and "-reflexao-" not in formulario
    with pytest.raises(ErroEntrada):
        revisao.preparar([ItemRevisao(simples, 1)])  # não sobrescreve
    with pytest.raises(ErroEntrada):
        revisao.comparar(execucoes)  # campos vazios
    respostas: dict[str, Any] = json.loads((tmp_path / RevisaoHumana.RESPOSTAS).read_text(encoding="utf-8"))
    rotulo: str
    for rotulo in ("R01-A", "R01-B"):
        respostas[rotulo]["criterios"] = {c: True for c in respostas[rotulo]["criterios"]}
        respostas[rotulo]["aprovaria"] = True
    respostas["R01-preferida"] = "R01-B"
    (tmp_path / RevisaoHumana.RESPOSTAS).write_text(json.dumps(respostas), encoding="utf-8")
    texto: str = revisao.comparar(execucoes)
    with pytest.raises(ErroEntrada):
        RevisaoHumana(tmp_path / "vazia", casos, REFERENCIA).comparar(execucoes)  # sem formulário
    assert "Concordância agente × humano por critério:** 2/16" in texto and "R01-B =" in texto


def test_consistencia_do_avaliador_em_textos_identicos(casos: dict[str, Caso]) -> None:
    """O mesmo texto com vereditos diferentes aparece como divergente; textos únicos ficam de fora."""
    aprovada: Execucao = execucao_falsa("R01-simples-r1", "simples", casos["R01"])
    reprovada: Execucao = execucao_falsa("R01-simples-r2", "simples", casos["R01"])
    assert reprovada.iteracoes[0].avaliacao is not None
    reprovada.iteracoes[0].avaliacao["aprovavel"] = False
    reprovada.iteracoes[0].avaliacao["resultados"][0]["atende"] = False
    relatorio: ConsistenciaAvaliador = ConsistenciaAvaliador([("p", aprovada), ("p", reprovada)])
    assert len(relatorio.grupos()) == 1
    assert "com veredito ou critérios diferentes:** 1" in relatorio.gerar(["p"])
