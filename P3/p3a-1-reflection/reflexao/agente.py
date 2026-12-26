"""Geração simples (linha de base) e agente com Reflection.

- `GeracaoSimples`: uma chamada ao gerador. A avaliação feita depois serve
  só para medir a qualidade; não muda a resposta.
- `AgenteReflexaoBasico` (nível Básico): gera, avalia, revisa uma vez com o
  diagnóstico e avalia a versão revisada. O ciclo é fixo: sempre há uma
  revisão; a decisão de parar entra no nível Intermediário.
"""

from __future__ import annotations

import time
from dataclasses import asdict
from typing import ClassVar

from reflexao.avaliador import AvaliadorBasico
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroLLM
from reflexao.llm import ClienteGemini
from reflexao.modelos import Avaliacao, Caso, Consumo, Execucao, Iteracao, RespostaLLM
from reflexao.prompts import Prompts
from reflexao.relogio import agora


class Gerador:
    """Papéis de geração e de refinamento (mesmo modelo, prompts diferentes)."""

    def __init__(self, cliente: ClienteGemini, prompts: Prompts) -> None:
        """Guarda o cliente do LLM e os prompts."""
        self.cliente: ClienteGemini = cliente
        self.prompts: Prompts = prompts

    def gerar(self, relato: str) -> RespostaLLM:
        """Orientação inicial a partir do relato."""
        return self.cliente.gerar(self.prompts.sistema("gerador"), Prompts.mensagem_gerador(relato))

    def refinar(self, relato: str, versao_atual: str, diagnostico: str) -> RespostaLLM:
        """Nova versão a partir da versão atual e do último diagnóstico."""
        return self.cliente.gerar(self.prompts.sistema("refinador"), Prompts.mensagem_refinador(relato, versao_atual, diagnostico))


def _texto(resposta: RespostaLLM) -> str:
    """Texto da resposta; resposta vazia é falha do LLM."""
    if not resposta.texto or not resposta.texto.strip():
        raise ErroLLM(f"O LLM devolveu resposta vazia (motivo de parada: {resposta.motivo_parada}).")
    return resposta.texto.strip()


class GeracaoSimples:
    """Linha de base: gera uma vez e entrega; avalia só para medir."""

    CONDICAO: ClassVar[str] = "simples"

    def __init__(self, gerador: Gerador, avaliador: AvaliadorBasico, configuracao: ConfiguracaoModelo) -> None:
        """Guarda gerador, avaliador de medição e configuração."""
        self.gerador: Gerador = gerador
        self.avaliador: AvaliadorBasico = avaliador
        self.configuracao: ConfiguracaoModelo = configuracao

    def executar(self, caso: Caso, repeticao: int = 1) -> Execucao:
        """Gera a orientação e mede a qualidade."""
        execucao: Execucao = Execucao(
            identificador=f"{caso.identificador}-{self.CONDICAO}-r{repeticao}", caso=caso.identificador, condicao=self.CONDICAO,
            repeticao=repeticao, data=agora(), parametros=self.configuracao.para_dict(), relato=caso.relato,
        )
        sistema: Consumo = Consumo()
        medicao: Consumo = Consumo()
        inicio: float = time.monotonic()
        try:
            resposta: RespostaLLM = self.gerador.gerar(caso.relato)
            sistema.somar(resposta)
            texto: str = _texto(resposta)
            avaliacao: Avaliacao
            chamadas: list[RespostaLLM]
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, texto)
            for chamada in chamadas:
                medicao.somar(chamada)
            execucao.iteracoes.append(Iteracao(1, "geracao", texto, avaliacao.para_dict(), "parar", "geração simples: entrega sem revisão"))
            execucao.resposta_final = texto
            execucao.avaliacao_final = avaliacao.para_dict()
            execucao.status_final = "entregue_sem_revisao"
            execucao.motivo_final = "geração simples: entrega sem revisão"
        except ErroLLM as erro:
            execucao.erro = str(erro)
            execucao.status_final = "erro"
        execucao.duracao_s = round(time.monotonic() - inicio, 3)
        execucao.consumo_sistema = asdict(sistema)
        execucao.consumo_medicao = asdict(medicao)
        return execucao


class AgenteReflexaoBasico:
    """Nível Básico: gerar → avaliar → revisar uma vez → avaliar a revisão."""

    CONDICAO: ClassVar[str] = "reflexao"

    def __init__(self, gerador: Gerador, avaliador: AvaliadorBasico, configuracao: ConfiguracaoModelo) -> None:
        """Guarda gerador, avaliador e configuração."""
        self.gerador: Gerador = gerador
        self.avaliador: AvaliadorBasico = avaliador
        self.configuracao: ConfiguracaoModelo = configuracao

    def executar(self, caso: Caso, repeticao: int = 1) -> Execucao:
        """Ciclo único de reflexão; registra as duas versões e as duas avaliações."""
        execucao: Execucao = Execucao(
            identificador=f"{caso.identificador}-{self.CONDICAO}-r{repeticao}", caso=caso.identificador, condicao=self.CONDICAO,
            repeticao=repeticao, data=agora(), parametros=self.configuracao.para_dict(), relato=caso.relato,
        )
        sistema: Consumo = Consumo()
        inicio: float = time.monotonic()
        try:
            resposta: RespostaLLM = self.gerador.gerar(caso.relato)
            sistema.somar(resposta)
            inicial: str = _texto(resposta)
            avaliacao: Avaliacao
            chamadas: list[RespostaLLM]
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, inicial)
            for chamada in chamadas:
                sistema.somar(chamada)
            execucao.iteracoes.append(Iteracao(1, "geracao", inicial, avaliacao.para_dict(), "continuar",
                                               "nível Básico: o ciclo sempre faz uma revisão orientada pelo diagnóstico"))

            resposta = self.gerador.refinar(caso.relato, inicial, AvaliadorBasico.diagnostico(avaliacao))
            sistema.somar(resposta)
            revisada: str = _texto(resposta)
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, revisada)
            for chamada in chamadas:
                sistema.somar(chamada)
            execucao.iteracoes.append(Iteracao(2, "refinamento", revisada, avaliacao.para_dict(), "parar",
                                               "nível Básico: ciclo único concluído"))
            execucao.resposta_final = revisada
            execucao.avaliacao_final = avaliacao.para_dict()
            execucao.status_final = "revisada_uma_vez"
            execucao.motivo_final = "nível Básico: ciclo único concluído"
        except ErroLLM as erro:
            execucao.erro = str(erro)
            execucao.status_final = "erro"
        execucao.duracao_s = round(time.monotonic() - inicio, 3)
        execucao.consumo_sistema = asdict(sistema)
        return execucao
