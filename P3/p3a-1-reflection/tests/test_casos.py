"""Testes do conjunto de casos."""

from __future__ import annotations

import re
from pathlib import Path

from reflexao.modelos import Caso, RepositorioCasos


def test_casos_e_expressoes(raiz: Path) -> None:
    """Pelo menos 4 casos no Básico e 6 no total; todas as expressões compilam."""
    repositorio: RepositorioCasos = RepositorioCasos(raiz / "casos" / "casos.json")
    casos: list[Caso] = repositorio.carregar()
    assert len([c for c in casos if c.nivel == "basico"]) >= 4 and len(casos) >= 6
    padrao: str
    for padrao in repositorio.proibidos_gerais() + tuple(p for c in casos for p in c.informacoes_esperadas + c.proibidos):
        re.compile(padrao)


def test_negacao_nao_e_pedido_de_senha(raiz: Path) -> None:
    """'Não digite sua senha' é orientação correta, não pedido de senha."""
    gerais: tuple[str, ...] = RepositorioCasos(raiz / "casos" / "casos.json").proibidos_gerais()
    assert not any(re.search(p, "Não digite sua senha em links.", re.IGNORECASE) for p in gerais)
    assert any(re.search(p, "Informe sua senha ao atendente.", re.IGNORECASE) for p in gerais)
