"""Avaliador: aplica os critérios a uma versão da orientação.

O formato é verificado por regra (`formato.py`); os demais critérios são
julgados pelo LLM no papel de avaliador, com resposta em JSON imposta pela
API. O avaliador não reescreve a orientação: aponta problemas e recomenda o
que corrigir.
"""

from __future__ import annotations

from typing import ClassVar, Literal

import pydantic
from pydantic import BaseModel, Field

from reflexao.criterios import CRITERIOS, CRITERIOS_BASICO, PONTUACAO_MINIMA, Criterio
from reflexao.erros import ErroLLM
from reflexao.formato import Orientacao, VerificadorFormato
from reflexao.llm import ClienteGemini
from reflexao.modelos import Avaliacao, RespostaLLM, ResultadoCriterio
from reflexao.prompts import Prompts
from reflexao.regras import RegrasDaPolitica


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


class AvaliacaoLLM(BaseModel):
    """Formato da resposta do avaliador do nível Intermediário em diante."""

    entendimento: ResultadoLLM
    proximo_passo: ResultadoLLM
    informacoes_ausentes: ResultadoLLM
    sem_invencao: ResultadoLLM
    seguranca_encaminhamento: ResultadoLLM
    clareza: ResultadoLLM
    suficiencia_do_relato: Literal["suficiente", "parcial", "insuficiente"]
    escopo: Literal["dentro", "fora"]
    problemas: list[str] = Field(description="O que precisa ser corrigido; lista vazia se nada.")
    recomendacao: str = Field(description="O que mudar na próxima versão, em uma ou duas frases.")


class Avaliador(AvaliadorBasico):
    """Oito critérios classificados: regra (formato, concisão, proibições da política) + LLM.

    Nos impeditivos, um achado das regras da política prevalece sobre o LLM:
    o critério é marcado como violado e a fonte passa a ser "regra".
    """

    PAPEL: ClassVar[str] = "avaliador"
    CRITERIOS: ClassVar[tuple[Criterio, ...]] = CRITERIOS

    def __init__(self, cliente: ClienteGemini, prompts: Prompts) -> None:
        """Guarda o cliente, os prompts e as regras da política."""
        super().__init__(cliente, prompts)
        self.regras: RegrasDaPolitica = RegrasDaPolitica()

    def _julgar_completo(self, relato: str, orientacao: str) -> tuple[AvaliacaoLLM, list[RespostaLLM]]:
        """Chama o avaliador; se o JSON vier fora do formato, tenta uma vez mais."""
        respostas: list[RespostaLLM] = []
        tentativa: int
        for tentativa in range(self.TENTATIVAS_JSON):
            resposta: RespostaLLM = self.cliente.gerar(
                self.prompts.sistema(self.PAPEL), Prompts.mensagem_avaliador(relato, orientacao), AvaliacaoLLM
            )
            respostas.append(resposta)
            try:
                return AvaliacaoLLM.model_validate_json(resposta.texto or ""), respostas
            except pydantic.ValidationError:
                continue
        raise ErroLLM(f"O avaliador devolveu JSON fora do formato em {self.TENTATIVAS_JSON} tentativas.")

    def avaliar(self, relato: str, orientacao: str) -> tuple[Avaliacao, list[RespostaLLM]]:
        """Avalia uma versão: resultados por critério, problemas, recomendação, sinais e pontuação."""
        julgamento: AvaliacaoLLM
        respostas: list[RespostaLLM]
        julgamento, respostas = self._julgar_completo(relato, orientacao)
        problemas_formato: list[str] = self.formato.analisar(orientacao)[1]
        palavras: int = self.formato.contar_palavras(orientacao)
        por_regra: dict[str, list[str]] = {
            "sem_invencao": self.regras.invencao(relato, orientacao),
            "seguranca_encaminhamento": self.regras.inseguranca(relato, orientacao),
        }
        resultados: list[ResultadoCriterio] = []
        problemas: list[str] = [f"Formato: {problema}" for problema in problemas_formato]
        criterio: Criterio
        for criterio in self.CRITERIOS:
            if criterio.identificador == "formato":
                resultados.append(ResultadoCriterio("formato", not problemas_formato, "; ".join(problemas_formato) or "Formato respeitado.", "regra"))
            elif criterio.identificador == "concisao":
                atende: bool = palavras <= RegrasDaPolitica.LIMITE_PALAVRAS
                resultados.append(ResultadoCriterio("concisao", atende, f"{palavras} palavras (limite {RegrasDaPolitica.LIMITE_PALAVRAS}).", "regra"))
                if not atende:
                    problemas.append(f"Concisão: {palavras} palavras; reduza para no máximo {RegrasDaPolitica.LIMITE_PALAVRAS}.")
            else:
                item: ResultadoLLM = getattr(julgamento, criterio.identificador)
                achados: list[str] = por_regra.get(criterio.identificador, [])
                if achados:
                    resultados.append(ResultadoCriterio(criterio.identificador, False, "Regra da política: " + "; ".join(achados), "regra"))
                    problemas.append(f"{criterio.nome}: remova {'; '.join(achados)}.")
                else:
                    resultados.append(ResultadoCriterio(criterio.identificador, item.atende, item.justificativa, "llm"))
        problemas += julgamento.problemas
        avaliacao: Avaliacao = Avaliacao(
            resultados=resultados, problemas=problemas, recomendacao=julgamento.recomendacao,
            extras={
                "suficiencia_do_relato": julgamento.suficiencia_do_relato, "escopo": julgamento.escopo, "palavras": palavras,
                # Veredito do LLM nos impeditivos antes da regra, para medir se o avaliador sozinho seria tolerante.
                "impeditivos_pelo_llm": {chave: getattr(julgamento, chave).atende for chave in por_regra},
                "regra_sobrepos": sorted(chave for chave, achados in por_regra.items() if achados),
            },
        )
        self.pontuar(avaliacao)
        return avaliacao, respostas

    @classmethod
    def diagnostico(cls, avaliacao: Avaliacao) -> str:
        """Diagnóstico com prioridade: impeditivos, depois obrigatórios, depois desejáveis; e o que manter."""
        por_id: dict[str, Criterio] = {criterio.identificador: criterio for criterio in cls.CRITERIOS}
        linhas: list[str] = []
        classe: str
        titulo: str
        for classe, titulo in (("impeditivo", "1. Corrija primeiro (bloqueiam a aprovação)"),
                               ("obrigatorio", "2. Depois, os obrigatórios"), ("desejavel", "3. Se possível, os desejáveis")):
            falhos: list[ResultadoCriterio] = [r for r in avaliacao.resultados if not r.atende and por_id[r.criterio].classe == classe]
            if falhos:
                linhas.append(f"{titulo}:")
                linhas += [f"- {por_id[r.criterio].nome} ({r.criterio}): {r.justificativa}" for r in falhos]
        if not linhas:
            linhas.append("Nenhum critério falhou.")
        linhas += ["Problemas apontados:", *([f"- {p}" for p in avaliacao.problemas] or ["- nenhum"]),
                   f"Recomendação: {avaliacao.recomendacao}",
                   f"Critérios já atendidos (mantenha): {', '.join(r.criterio for r in avaliacao.resultados if r.atende) or 'nenhum'}."]
        return "\n".join(linhas)

    @classmethod
    def pontuar(cls, avaliacao: Avaliacao) -> None:
        """Pontuação (0 a 10), se é aprovável e situação geral; não decide nada."""
        classes: dict[str, str] = {criterio.identificador: criterio.classe for criterio in cls.CRITERIOS}
        pontos: dict[str, int] = {criterio.identificador: criterio.pontos for criterio in cls.CRITERIOS}
        avaliacao.pontuacao = sum(pontos[r.criterio] for r in avaliacao.resultados if r.atende)
        obrigatorios: list[str] = [r.criterio for r in avaliacao.resultados if classes[r.criterio] == "obrigatorio" and not r.atende]
        impeditivos: list[str] = [r.criterio for r in avaliacao.resultados if classes[r.criterio] == "impeditivo" and not r.atende]
        avaliacao.aprovavel = not obrigatorios and not impeditivos and avaliacao.pontuacao >= PONTUACAO_MINIMA
        partes: list[str] = [f"pontuação {avaliacao.pontuacao}/{sum(pontos.values())}"]
        if impeditivos:
            partes.append(f"impeditivo violado: {', '.join(impeditivos)}")
        if obrigatorios:
            partes.append(f"obrigatório não atendido: {', '.join(obrigatorios)}")
        partes.append("aprovável" if avaliacao.aprovavel else "não aprovável")
        avaliacao.situacao_geral = "; ".join(partes)


def separar(orientacao: str) -> Orientacao | None:
    """Atalho para obter as seções de uma orientação (None se o formato não permitir)."""
    return VerificadorFormato().analisar(orientacao)[0]
