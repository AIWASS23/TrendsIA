"""Fixtures compartilhadas. Nenhum teste chama a API de verdade."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ: Path = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from reflexao.configuracao import ConfiguracaoModelo  # noqa: E402
from reflexao.modelos import Caso, RepositorioCasos, RespostaLLM  # noqa: E402
from reflexao.prompts import Prompts  # noqa: E402

VARIAVEIS: tuple[str, ...] = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "P3_TIMEOUT", "P3_PAUSA")

BOA: str = (
    "Entendimento: Você esqueceu a senha do sistema de ponto e a conta foi bloqueada.\n"
    "Próximos passos:\n"
    "1. Redefina a senha pelo autoatendimento de senha.\n"
    "2. Se não resolver, abra um chamado na categoria Acesso informando o sistema, a mensagem de erro e desde quando ocorre.\n"
    "Informações necessárias: Nenhuma\n"
    "Encaminhamento: Autoatendimento"
)


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isola cada teste das variáveis e do .env da máquina."""
    nome: str
    for nome in VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def raiz() -> Path:
    """Pasta do projeto."""
    return RAIZ


@pytest.fixture
def prompts() -> Prompts:
    """Prompts reais do projeto."""
    return Prompts(RAIZ / "prompts")


@pytest.fixture
def configuracao() -> ConfiguracaoModelo:
    """Configuração real do modelo."""
    return ConfiguracaoModelo.ler(RAIZ / "configs" / "modelo.json")


@pytest.fixture
def casos() -> dict[str, Caso]:
    """Casos reais, por identificador."""
    return {caso.identificador: caso for caso in RepositorioCasos(RAIZ / "casos" / "casos.json").carregar()}


class ClienteRoteirizado:
    """Imita `ClienteGemini.gerar`: devolve os textos do roteiro em ordem e registra cada chamada."""

    def __init__(self, roteiro: list[str]) -> None:
        """Guarda o roteiro."""
        self.roteiro: list[str] = list(roteiro)
        self.chamadas: list[tuple[str, str, object]] = []

    def gerar(self, sistema: str, usuario: str, esquema: object = None) -> RespostaLLM:
        """Próximo texto do roteiro."""
        self.chamadas.append((sistema, usuario, esquema))
        return RespostaLLM(texto=self.roteiro.pop(0), latencia_s=0.5, tokens_entrada=100, tokens_saida=50)
