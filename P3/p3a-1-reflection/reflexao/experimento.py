"""Execução dos casos nas condições comparadas e registro em JSONL."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from reflexao.modelos import Caso, Execucao


class Executor(Protocol):
    """Qualquer condição comparada (geração simples ou agente)."""

    def executar(self, caso: Caso, repeticao: int = 1) -> Execucao:
        """Executa um caso e devolve o registro."""
        ...


class ErroExperimento(Exception):
    """Experimento interrompido (por exemplo, falhas seguidas do LLM)."""


class RegistroJSONL:
    """Grava um objeto por linha, à medida que as execuções acontecem."""

    def __init__(self, caminho: Path) -> None:
        """Guarda o caminho do arquivo."""
        self.caminho: Path = caminho

    def adicionar(self, dados: dict[str, Any]) -> None:
        """Acrescenta uma linha."""
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self.caminho.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(dados, ensure_ascii=False) + "\n")

    def ler(self) -> list[dict[str, Any]]:
        """Todas as linhas gravadas."""
        if not self.caminho.is_file():
            return []
        return [json.loads(linha) for linha in self.caminho.read_text(encoding="utf-8").splitlines() if linha.strip()]


@dataclass
class Metadados:
    """Condições do experimento, para reprodução."""

    inicio: str
    nivel: str
    condicoes: list[str]
    casos: list[str]
    repeticoes: int
    parametros: dict[str, Any]
    hash_prompts: dict[str, str] = field(default_factory=dict)
    agente: dict[str, Any] = field(default_factory=dict)
    fim: str | None = None

    def gravar(self, caminho: Path) -> None:
        """Grava em JSON."""
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def ler(cls, caminho: Path) -> Metadados:
        """Lê os metadados gravados."""
        return cls(**json.loads(caminho.read_text(encoding="utf-8")))


class Experimento:
    """Roda cada caso em cada condição, com repetições, na ordem caso → repetição → condição.

    As condições de um mesmo caso rodam em sequência, sob condições de rede e
    de carga parecidas.
    """

    def __init__(
        self, executores: Mapping[str, Executor], casos: Sequence[Caso], repeticoes: int, registro: RegistroJSONL,
        limite_erros_seguidos: int = 3,
    ) -> None:
        """Define o que será executado e onde será registrado."""
        if repeticoes < 1:
            raise ValueError("O número de repetições deve ser pelo menos 1.")
        self.executores: dict[str, Executor] = dict(executores)
        self.casos: tuple[Caso, ...] = tuple(casos)
        self.repeticoes: int = repeticoes
        self.registro: RegistroJSONL = registro
        self.limite_erros_seguidos: int = limite_erros_seguidos

    def total(self) -> int:
        """Número de execuções previstas."""
        return len(self.casos) * self.repeticoes * len(self.executores)

    def executar(self, avisar: Callable[[str], None] = lambda _texto: None) -> list[Execucao]:
        """Executa tudo; para depois de falhas seguidas."""
        execucoes: list[Execucao] = []
        erros_seguidos: int = 0
        caso: Caso
        for caso in self.casos:
            repeticao: int
            for repeticao in range(1, self.repeticoes + 1):
                condicao: str
                executor: Executor
                for condicao, executor in self.executores.items():
                    execucao: Execucao = executor.executar(caso, repeticao)
                    self.registro.adicionar(execucao.para_dict())
                    execucoes.append(execucao)
                    avisar(f"[{len(execucoes)}/{self.total()}] {execucao.identificador}: {execucao.status_final}"
                           f" ({execucao.consumo_sistema.get('chamadas', 0)} chamadas){' — ' + execucao.erro if execucao.erro else ''}")
                    erros_seguidos = erros_seguidos + 1 if execucao.erro else 0
                    if erros_seguidos >= self.limite_erros_seguidos:
                        raise ErroExperimento(f"{erros_seguidos} falhas seguidas; última: {execucao.erro}")
        return execucoes
