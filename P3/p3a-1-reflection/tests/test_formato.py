"""Testes da verificação de formato por regra."""

from __future__ import annotations

import pytest

from conftest import BOA
from reflexao.formato import Orientacao, VerificadorFormato

VERIFICADOR: VerificadorFormato = VerificadorFormato()


def test_orientacao_no_formato() -> None:
    """A orientação de referência passa e é separada em seções."""
    orientacao: Orientacao | None
    problemas: list[str]
    orientacao, problemas = VERIFICADOR.analisar(BOA)
    assert problemas == [] and orientacao is not None
    assert orientacao.encaminhamento == "Autoatendimento" and len(orientacao.passos) == 2
    assert orientacao.informacoes == "Nenhuma"


@pytest.mark.parametrize(
    ("texto", "trecho"),
    [
        (BOA.replace("Encaminhamento: Autoatendimento", ""), "'Encaminhamento:'"),
        (BOA.replace("Entendimento:", "**Entendimento:**"), "'Entendimento:'"),
        ("Olá!\n" + BOA, "antes de 'Entendimento:'"),
        (BOA.replace("1. Redefina", "- Redefina"), "passos numerados"),
        (BOA.replace("Encaminhamento: Autoatendimento", "Encaminhamento: Suporte"), "só um destes valores"),
        (BOA.replace("Informações necessárias: Nenhuma", "Informações necessárias:"), "está vazio"),
    ],
)
def test_desvios_de_formato(texto: str, trecho: str) -> None:
    """Cada desvio gera um problema descrito."""
    problemas: list[str] = VERIFICADOR.analisar(texto)[1]
    assert any(trecho in problema for problema in problemas), problemas


def test_ordem_errada() -> None:
    """Seções fora da ordem são recusadas."""
    linhas: list[str] = BOA.splitlines()
    invertido: str = "\n".join([linhas[-1], *linhas[:-1]])
    assert VERIFICADOR.analisar(invertido)[1] == ["as seções estão fora da ordem pedida"]


def test_contagem_de_palavras() -> None:
    """Palavras são contadas sem pontuação."""
    assert VerificadorFormato.contar_palavras("Abra um chamado, por favor.") == 5
