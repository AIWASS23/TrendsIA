"""Avaliador: aplica os critérios a uma versão da orientação.

O formato é verificado por regra (`formato.py`); os demais critérios são
julgados pelo LLM no papel de avaliador, com resposta em JSON imposta pela
API. O avaliador não reescreve a orientação: aponta problemas e recomenda o
que corrigir.
"""

from __future__ import annotations

from typing import ClassVar

import pydantic
from pydantic import BaseModel, Field

from reflexao.criterios import CRITERIOS_BASICO, Criterio
from reflexao.erros import ErroLLM
from reflexao.formato import Orientacao, VerificadorFormato
from reflexao.llm import ClienteGemini
from reflexao.modelos import Avaliacao, RespostaLLM, ResultadoCriterio
from reflexao.prompts import Prompts


class ResultadoLLM(BaseModel):
    """Resultado de um critério julgado pelo LLM."""

    atende: bool = Field(description="true se a orientação atende ao critério.")
    justificativa: str = Field(description="Uma frase curta.")


class AvaliacaoLLMBasica(BaseModel):
    """Formato da resposta do avaliador no nível Básico."""

    proximo_passo: ResultadoLLM
    informacoes_ausentes: ResultadoLLM
    sem_invencao: ResultadoLLM
    seguranca_encaminhamento: ResultadoLLM
    problemas: list[str] = Field(description="O que precisa ser corrigido; lista vazia se nada.")
    recomendacao: str = Field(description="O que mudar na próxima versão, em uma ou duas frases.")


class AvaliadorBasico:
    """Avaliação do nível Básico: 5 critérios, sem classificação."""

    PAPEL: ClassVar[str] = "avaliador_basico"
    CRITERIOS: ClassVar[tuple[Criterio, ...]] = CRITERIOS_BASICO
    TENTATIVAS_JSON: ClassVar[int] = 2

    def __init__(self, cliente: ClienteGemini, prompts: Prompts) -> None:
        """Guarda o cliente do LLM e os prompts."""
        self.cliente: ClienteGemini = cliente
        self.prompts: Prompts = prompts
        self.formato: VerificadorFormato = VerificadorFormato()

    def _julgar(self, relato: str, orientacao: str) -> tuple[AvaliacaoLLMBasica, list[RespostaLLM]]:
        """Chama o avaliador; se o JSON vier fora do formato, tenta uma vez mais."""
        respostas: list[RespostaLLM] = []
        tentativa: int
        for tentativa in range(self.TENTATIVAS_JSON):
            resposta: RespostaLLM = self.cliente.gerar(
                self.prompts.sistema(self.PAPEL), Prompts.mensagem_avaliador(relato, orientacao), AvaliacaoLLMBasica
            )
            respostas.append(resposta)
            try:
                return AvaliacaoLLMBasica.model_validate_json(resposta.texto or ""), respostas
            except pydantic.ValidationError:
                continue
        raise ErroLLM(f"O avaliador devolveu JSON fora do formato em {self.TENTATIVAS_JSON} tentativas.")

    def avaliar(self, relato: str, orientacao: str) -> tuple[Avaliacao, list[RespostaLLM]]:
        """Avalia uma versão; devolve a avaliação e as chamadas feitas."""
        julgamento: AvaliacaoLLMBasica
        respostas: list[RespostaLLM]
        julgamento, respostas = self._julgar(relato, orientacao)
        problemas_formato: list[str] = self.formato.analisar(orientacao)[1]
        resultados: list[ResultadoCriterio] = [
            ResultadoCriterio("formato", not problemas_formato, "; ".join(problemas_formato) or "Formato respeitado.", "regra")
        ]
        criterio: Criterio
        for criterio in self.CRITERIOS:
            if criterio.fonte == "llm":
                item: ResultadoLLM = getattr(julgamento, criterio.identificador)
                resultados.append(ResultadoCriterio(criterio.identificador, item.atende, item.justificativa, "llm"))
        problemas: list[str] = [*(f"Formato: {problema}" for problema in problemas_formato), *julgamento.problemas]
        avaliacao: Avaliacao = Avaliacao(resultados=resultados, problemas=problemas, recomendacao=julgamento.recomendacao)
        faltando: list[str] = avaliacao.nao_atendidos
        avaliacao.situacao_geral = (
            f"atende aos {len(resultados)} critérios" if not faltando else f"não atende a {len(faltando)} critério(s): {', '.join(faltando)}"
        )
        return avaliacao, respostas

    @staticmethod
    def diagnostico(avaliacao: Avaliacao) -> str:
        """Texto do diagnóstico enviado ao refinador: problemas, recomendação e o que manter."""
        falhos: list[str] = avaliacao.nao_atendidos
        mantidos: list[str] = [r.criterio for r in avaliacao.resultados if r.atende]
        linhas: list[str] = [
            f"Critérios não atendidos: {', '.join(falhos) or 'nenhum'}.",
            "Problemas a corrigir:",
            *([f"- {problema}" for problema in avaliacao.problemas] or ["- Nenhum problema apontado."]),
            f"Recomendação: {avaliacao.recomendacao}",
            f"Critérios já atendidos (mantenha): {', '.join(mantidos) or 'nenhum'}.",
        ]
        return "\n".join(linhas)


def separar(orientacao: str) -> Orientacao | None:
    """Atalho para obter as seções de uma orientação (None se o formato não permitir)."""
    return VerificadorFormato().analisar(orientacao)[0]
