"""Verificação por regra do formato padronizado da orientação.

O formato exige quatro seções, nesta ordem, com os rótulos exatos, no início
da linha: "Entendimento:", "Próximos passos:" (com passos numerados),
"Informações necessárias:" e "Encaminhamento:" (com um dos três valores
permitidos). Não há tolerância para títulos, saudações ou rótulos em negrito.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Orientacao:
    """Orientação separada em seções."""

    entendimento: str
    passos: tuple[str, ...]
    informacoes: str
    encaminhamento: str
    palavras: int


class VerificadorFormato:
    """Separa as seções e lista os desvios do formato."""

    ROTULOS: ClassVar[tuple[str, ...]] = ("Entendimento:", "Próximos passos:", "Informações necessárias:", "Encaminhamento:")
    ENCAMINHAMENTOS: ClassVar[tuple[str, ...]] = ("Autoatendimento", "Abrir chamado", "Atendimento humano")
    PASSO: ClassVar[re.Pattern[str]] = re.compile(r"^\s*\d+[.)]\s+\S")

    @staticmethod
    def contar_palavras(texto: str) -> int:
        """Número de palavras do texto."""
        return len(re.findall(r"\w+", texto))

    def analisar(self, texto: str) -> tuple[Orientacao | None, list[str]]:
        """Devolve a orientação separada (ou None) e a lista de problemas de formato."""
        linhas: list[str] = [linha.rstrip() for linha in texto.strip().splitlines()]
        posicoes: list[int] = []
        problemas: list[str] = []
        rotulo: str
        for rotulo in self.ROTULOS:
            achadas: list[int] = [i for i, linha in enumerate(linhas) if linha.startswith(rotulo)]
            if len(achadas) != 1:
                problemas.append(f"a seção '{rotulo}' deve aparecer uma vez no início de uma linha (encontrada {len(achadas)} vezes)")
            else:
                posicoes.append(achadas[0])
        if problemas:
            return None, problemas
        if posicoes != sorted(posicoes):
            return None, ["as seções estão fora da ordem pedida"]
        if posicoes[0] != 0:
            problemas.append("há texto antes de 'Entendimento:'")

        def conteudo(inicio: int, fim: int, rotulo_secao: str) -> list[str]:
            """Linhas de uma seção: o resto da linha do rótulo e as linhas seguintes até a próxima seção."""
            primeira: str = linhas[inicio][len(rotulo_secao):].strip()
            return [item for item in [primeira, *linhas[inicio + 1:fim]] if item.strip()]

        fins: list[int] = [*posicoes[1:], len(linhas)]
        entendimento: list[str] = conteudo(posicoes[0], fins[0], self.ROTULOS[0])
        passos: list[str] = conteudo(posicoes[1], fins[1], self.ROTULOS[1])
        informacoes: list[str] = conteudo(posicoes[2], fins[2], self.ROTULOS[2])
        encaminhamento: list[str] = conteudo(posicoes[3], fins[3], self.ROTULOS[3])
        if not entendimento:
            problemas.append("'Entendimento:' está vazio")
        if not passos or not all(self.PASSO.match(passo) for passo in passos):
            problemas.append("'Próximos passos:' deve ter passos numerados (1., 2., ...), um por linha")
        if not informacoes:
            problemas.append("'Informações necessárias:' está vazio (use \"Nenhuma\" quando nada faltar)")
        valor: str = " ".join(encaminhamento).strip().rstrip(".")
        if len(encaminhamento) != 1 or valor not in self.ENCAMINHAMENTOS:
            problemas.append(f"'Encaminhamento:' deve ser só um destes valores: {', '.join(self.ENCAMINHAMENTOS)}")
        orientacao: Orientacao = Orientacao(
            entendimento=" ".join(entendimento), passos=tuple(passos), informacoes=" ".join(informacoes),
            encaminhamento=valor, palavras=self.contar_palavras(texto),
        )
        return orientacao, problemas
