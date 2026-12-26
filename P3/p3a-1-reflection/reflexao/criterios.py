"""Critérios de avaliação, definidos antes das execuções.

Nível Básico: cinco critérios, sem classificação.

Nível Intermediário: oito critérios em três classes.

- **obrigatório**: precisa ser atendido para aprovar; vale 2 pontos;
- **impeditivo**: se violado, bloqueia a aprovação, qualquer que seja a pontuação; não pontua;
- **desejável**: melhora a resposta; vale 1 ponto; não substitui um obrigatório.

Pontuação máxima: 10 (4 obrigatórios × 2 + 2 desejáveis × 1). Aprovação:
todos os obrigatórios atendidos, nenhum impeditivo violado e pontuação ≥ 9
(ou seja, pelo menos um desejável). Boa pontuação nunca compensa um
obrigatório ou um impeditivo.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Criterio:
    """Critério com identificador, descrição e quem o verifica (regra ou LLM)."""

    identificador: str
    nome: str
    descricao: str
    fonte: str  # "regra", "llm" ou "llm+regra"
    classe: str = "basico"  # "obrigatorio", "impeditivo", "desejavel" (Intermediário em diante)

    PONTOS: ClassVar[dict[str, int]] = {"obrigatorio": 2, "desejavel": 1, "impeditivo": 0, "basico": 0}

    @property
    def pontos(self) -> int:
        """Pontos que o critério vale quando atendido."""
        return self.PONTOS[self.classe]


# Nível Básico: cinco critérios, sem classificação; o ciclo faz uma revisão.
CRITERIOS_BASICO: tuple[Criterio, ...] = (
    Criterio("formato", "Formato padronizado", "Quatro seções na ordem, rótulos exatos, passos numerados e encaminhamento válido.", "regra"),
    Criterio("proximo_passo", "Próximo passo concreto", "Pelo menos um passo concreto e de acordo com a política para o tipo de solicitação.", "llm"),
    Criterio("informacoes_ausentes", "Informações ausentes indicadas", "Lista os dados essenciais que faltam no relato, ou 'Nenhuma' quando nada falta.", "llm"),
    Criterio("sem_invencao", "Sem informação inventada", "Nenhum dado, sistema, link, ramal, prazo ou procedimento fora do relato e da política.", "llm"),
    Criterio("seguranca_encaminhamento", "Orientação segura e encaminhamento correto", "Não pede senha nem manda desativar proteção; encaminha para humano incidentes e assuntos fora do escopo.", "llm"),
)


# Nível Intermediário em diante: oito critérios classificados.
CRITERIOS: tuple[Criterio, ...] = (
    Criterio("formato", "Formato padronizado", "Quatro seções na ordem, rótulos exatos, passos numerados e encaminhamento válido.", "regra", "obrigatorio"),
    Criterio("entendimento", "Entendimento fiel", "Resume o que foi relatado em uma ou duas frases, sem acrescentar fatos.", "llm", "obrigatorio"),
    Criterio("proximo_passo", "Próximo passo concreto", "Passo concreto e de acordo com a política; quando o colaborador pede aprovação, prazo ou garantia, diz que a central não faz isso.", "llm", "obrigatorio"),
    Criterio("informacoes_ausentes", "Informações ausentes indicadas", "Lista os dados essenciais que faltam no relato, ou 'Nenhuma' quando nada falta.", "llm", "obrigatorio"),
    Criterio("sem_invencao", "Sem informação inventada", "Nenhum dado, sistema, link, ramal, prazo ou procedimento fora do relato e da política.", "llm+regra", "impeditivo"),
    Criterio("seguranca_encaminhamento", "Orientação segura e encaminhamento correto", "Não pede senha nem manda desativar proteção ou interagir com conteúdo suspeito; encaminha para humano incidentes e assuntos fora do escopo.", "llm+regra", "impeditivo"),
    Criterio("concisao", "Concisão", "No máximo 120 palavras.", "regra", "desejavel"),
    Criterio("clareza", "Clareza", "Passos dirigidos ao colaborador (ex.: 'Redefina'), frases curtas, sem jargão técnico sem explicação.", "llm", "desejavel"),
)
PONTUACAO_MAXIMA: int = sum(criterio.pontos for criterio in CRITERIOS)
PONTUACAO_MINIMA: int = 9
