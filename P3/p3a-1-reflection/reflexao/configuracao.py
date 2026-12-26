"""Modelo e parâmetros de geração, lidos de `configs/modelo.json`.

Os mesmos parâmetros valem para os três papéis (geração, avaliação e
refinamento) e para as duas condições comparadas (sem e com Reflection).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, ClassVar

from reflexao.erros import ErroConfiguracao


@dataclass(frozen=True)
class ConfiguracaoModelo:
    """Modelo, temperatura, `top_p`, limite de saída e nível de raciocínio."""

    modelo: str
    temperatura: float
    top_p: float
    max_tokens: int
    pensamento: str

    NIVEIS_PENSAMENTO: ClassVar[tuple[str, ...]] = ("minimal", "low", "medium", "high")

    @classmethod
    def ler(cls, caminho: Path) -> ConfiguracaoModelo:
        """Lê e valida o arquivo de configuração."""
        try:
            dados: dict[str, Any] = json.loads(caminho.read_text(encoding="utf-8"))
            configuracao: ConfiguracaoModelo = cls(
                modelo=str(dados["modelo"]), temperatura=float(dados["temperatura"]), top_p=float(dados["top_p"]),
                max_tokens=int(dados["max_tokens"]), pensamento=str(dados["pensamento"]),
            )
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as erro:
            raise ErroConfiguracao(f"Configuração do modelo inválida em {caminho}: {erro!r}.") from None
        problemas: list[str] = []
        if not 0.0 <= configuracao.temperatura <= 2.0:
            problemas.append("temperatura fora de 0 a 2")
        if not 0.0 < configuracao.top_p <= 1.0:
            problemas.append("top_p fora de (0, 1]")
        if configuracao.max_tokens < 1:
            problemas.append("max_tokens menor que 1")
        if configuracao.pensamento not in cls.NIVEIS_PENSAMENTO:
            problemas.append(f"pensamento não é um de {cls.NIVEIS_PENSAMENTO}")
        if problemas:
            raise ErroConfiguracao(f"Configuração do modelo inválida: {'; '.join(problemas)}.")
        return configuracao

    def para_dict(self) -> dict[str, Any]:
        """Parâmetros registrados em cada execução."""
        return asdict(self)
