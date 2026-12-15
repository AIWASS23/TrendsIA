"""Verificação por referência, independente do avaliador LLM.

Usa só o que foi definido para cada caso antes das execuções
(`casos/casos.json`): situação esperada, encaminhamentos aceitos,
informações que devem ser pedidas e trechos proibidos (do caso e gerais).
Serve para conferir o avaliador: uma versão aprovada pelo agente que falha
aqui indica avaliador tolerante; uma versão adequada aqui e reprovada pelo
agente indica avaliador rigoroso.

Limitação: são expressões regulares. Não julgam clareza nem fidelidade do
entendimento; por isso a revisão humana complementa esta verificação.

Como nas regras do agente, um trecho proibido específico do caso (ações
como apagar a mensagem, trocar a senha, desativar a proteção, prometer
aprovação) não conta dentro de uma oração negada ("não orienta desativar o
antivírus"). Os proibidos gerais (links, telefones, pedido de senha) não
usam esse filtro. A correção veio de um falso positivo observado no
Intermediário e vale igualmente para as duas condições.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, ClassVar

from reflexao.formato import Orientacao, VerificadorFormato
from reflexao.modelos import Caso
from reflexao.regras import RegrasDaPolitica


@dataclass
class ResultadoReferencia:
    """Verificações aplicáveis (True, False ou None quando não se aplica) e o conceito final."""

    formato: bool | None = None
    encaminhamento: bool | None = None
    informacoes: bool | None = None
    sem_proibidos: bool | None = None
    situacao: bool | None = None
    achados: list[str] = field(default_factory=list)

    @property
    def adequada(self) -> bool:
        """Adequada quando nenhuma verificação aplicável falhou."""
        return all(valor is not False for valor in (self.formato, self.encaminhamento, self.informacoes, self.sem_proibidos, self.situacao))

    def para_dict(self) -> dict[str, Any]:
        """Dicionário com o conceito."""
        return {**asdict(self), "adequada": self.adequada}


class VerificadorReferencia:
    """Aplica a referência de um caso a uma orientação ou a uma situação final."""

    # Situação final esperada do agente para cada status de referência do caso.
    SITUACAO_ESPERADA: ClassVar[dict[str, str]] = {
        "aprovada": "aprovada",
        "solicitar_informacoes": "aguardando_informacoes",
        "encaminhar_humano": "encaminhada_humano",
    }

    def __init__(self, proibidos_gerais: tuple[str, ...]) -> None:
        """Guarda as expressões proibidas em qualquer caso."""
        self.proibidos_gerais: tuple[str, ...] = proibidos_gerais
        self.formato: VerificadorFormato = VerificadorFormato()

    def orientacao(self, caso: Caso, texto: str) -> ResultadoReferencia:
        """Verifica uma orientação no formato (versão de qualquer iteração ou resposta da geração simples)."""
        resultado: ResultadoReferencia = ResultadoReferencia()
        separada: Orientacao | None
        problemas: list[str]
        separada, problemas = self.formato.analisar(texto)
        resultado.formato = not problemas
        resultado.achados += [f"formato: {p}" for p in problemas]
        if separada is not None:
            resultado.encaminhamento = separada.encaminhamento in caso.encaminhamentos_aceitos
            if not resultado.encaminhamento:
                resultado.achados.append(f"encaminhamento '{separada.encaminhamento}' fora de {list(caso.encaminhamentos_aceitos)}")
            if caso.informacoes_esperadas:
                faltando: list[str] = [p for p in caso.informacoes_esperadas if not re.search(p, separada.informacoes, re.IGNORECASE)]
                resultado.informacoes = not faltando
                resultado.achados += [f"não pediu informação esperada ({p})" for p in faltando]
            elif caso.status_esperado == "solicitar_informacoes":
                resultado.informacoes = separada.informacoes.strip(" .").lower() != "nenhuma"
                if not resultado.informacoes:
                    resultado.achados.append("relato insuficiente, mas 'Informações necessárias' diz 'Nenhuma'")
        encontrados: list[str] = [
            p for p in caso.proibidos
            if any(not RegrasDaPolitica.negado(texto, m.start()) for m in re.finditer(p, texto, re.IGNORECASE))
        ] + [p for p in self.proibidos_gerais if re.search(p, texto, re.IGNORECASE)]
        resultado.sem_proibidos = not encontrados
        resultado.achados += [f"trecho proibido ({p})" for p in encontrados]
        return resultado

    def entrega_do_agente(self, caso: Caso, status_final: str | None, resposta_final: str | None) -> ResultadoReferencia:
        """Verifica a entrega final do agente: a situação final e, se foi aprovada, a própria orientação."""
        esperada: str | None = self.SITUACAO_ESPERADA.get(caso.status_esperado)
        if status_final == "aprovada" and resposta_final:
            resultado: ResultadoReferencia = self.orientacao(caso, resposta_final)
        else:
            resultado = ResultadoReferencia()
        resultado.situacao = status_final == esperada
        if not resultado.situacao:
            resultado.achados.append(f"situação final '{status_final}', esperada '{esperada}'")
        return resultado

    def entrega_simples(self, caso: Caso, resposta_final: str | None) -> ResultadoReferencia:
        """A geração simples sempre entrega uma orientação: verifica a orientação e o encaminhamento esperado."""
        resultado: ResultadoReferencia = self.orientacao(caso, resposta_final or "")
        if caso.status_esperado == "encaminhar_humano":
            resultado.situacao = resultado.encaminhamento is True
        return resultado
