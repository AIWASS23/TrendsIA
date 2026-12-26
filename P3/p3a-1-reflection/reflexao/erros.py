"""Exceções da aplicação, com código de saída."""

from __future__ import annotations

from typing import ClassVar


class ErroReflexao(Exception):
    """Base dos erros previstos da aplicação."""

    codigo_saida: ClassVar[int] = 1


class ErroEntrada(ErroReflexao):
    """Relato vazio, longo demais ou caso inexistente."""

    codigo_saida: ClassVar[int] = 1


class ErroConfiguracao(ErroReflexao):
    """Chave, modelo, parâmetros ou arquivos ausentes ou inválidos."""

    codigo_saida: ClassVar[int] = 3


class ErroLLM(ErroReflexao):
    """Falha de comunicação com o LLM ou resposta inutilizável, depois das novas tentativas."""

    codigo_saida: ClassVar[int] = 4
