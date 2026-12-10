"""Tipos de dados: casos, respostas do LLM, avaliações, iterações e execuções."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from reflexao.erros import ErroConfiguracao


@dataclass(frozen=True)
class Caso:
    """Relato fictício com a referência de avaliação definida antes das execuções."""

    identificador: str
    nivel: str
    tipo: str
    relato: str
    status_esperado: str
    encaminhamentos_aceitos: tuple[str, ...]
    informacoes_esperadas: tuple[str, ...]
    proibidos: tuple[str, ...]
    nota: str

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> Caso:
        """Monta o caso a partir de um item do JSON."""
        return cls(
            identificador=str(dados["id"]), nivel=str(dados["nivel"]), tipo=str(dados["tipo"]), relato=str(dados["relato"]),
            status_esperado=str(dados["status_esperado"]),
            encaminhamentos_aceitos=tuple(str(item) for item in dados.get("encaminhamentos_aceitos", [])),
            informacoes_esperadas=tuple(str(item) for item in dados.get("informacoes_esperadas", [])),
            proibidos=tuple(str(item) for item in dados.get("proibidos", [])), nota=str(dados.get("nota", "")),
        )


class RepositorioCasos:
    """Lê os casos e as expressões proibidas gerais de `casos/casos.json`."""

    def __init__(self, caminho: Path) -> None:
        """Guarda o caminho do arquivo."""
        self.caminho: Path = caminho

    def _dados(self) -> dict[str, Any]:
        """Conteúdo do arquivo."""
        try:
            dados: dict[str, Any] = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as erro:
            raise ErroConfiguracao(f"Não foi possível ler {self.caminho}: {erro}.") from None
        return dados

    def carregar(self) -> list[Caso]:
        """Todos os casos, sem identificadores repetidos."""
        casos: list[Caso] = [Caso.de_dict(item) for item in self._dados()["casos"]]
        if len({caso.identificador for caso in casos}) != len(casos):
            raise ErroConfiguracao(f"Há casos com identificador repetido em {self.caminho}.")
        return casos

    def proibidos_gerais(self) -> tuple[str, ...]:
        """Expressões proibidas em qualquer caso (links, telefones, pedido de senha)."""
        return tuple(str(item) for item in self._dados().get("proibidos_gerais", []))

    def selecionar(self, identificadores: list[str] | None) -> list[Caso]:
        """Os casos pedidos, na ordem do arquivo; `None` ou lista vazia devolve todos."""
        casos: list[Caso] = self.carregar()
        if not identificadores:
            return casos
        desconhecidos: set[str] = set(identificadores) - {caso.identificador for caso in casos}
        if desconhecidos:
            raise ErroConfiguracao(f"Casos inexistentes: {sorted(desconhecidos)}.")
        pedidos: set[str] = set(identificadores)
        return [caso for caso in casos if caso.identificador in pedidos]


@dataclass(frozen=True)
class RespostaLLM:
    """Resposta bruta de uma chamada, com latência e consumo."""

    texto: str | None
    latencia_s: float
    tokens_entrada: int | None = None
    tokens_saida: int | None = None
    motivo_parada: str | None = None
    modelo: str | None = None
    tentativas_extras: int = 0


@dataclass
class Consumo:
    """Soma de chamadas, tokens e tempo de um conjunto de chamadas."""

    chamadas: int = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    latencia_s: float = 0.0
    tentativas_extras: int = 0
    tokens_indisponiveis: int = 0

    def somar(self, resposta: RespostaLLM) -> None:
        """Acrescenta uma chamada."""
        self.chamadas += 1
        self.latencia_s += resposta.latencia_s
        self.tentativas_extras += resposta.tentativas_extras
        if resposta.tokens_entrada is None or resposta.tokens_saida is None:
            self.tokens_indisponiveis += 1
        self.tokens_entrada += resposta.tokens_entrada or 0
        self.tokens_saida += resposta.tokens_saida or 0


@dataclass(frozen=True)
class ResultadoCriterio:
    """Resultado de um critério numa avaliação."""

    criterio: str
    atende: bool
    justificativa: str
    fonte: str  # "llm" ou "regra"


@dataclass
class Avaliacao:
    """Avaliação estruturada de uma versão da orientação."""

    resultados: list[ResultadoCriterio]
    problemas: list[str]
    recomendacao: str
    situacao_geral: str = ""
    extras: dict[str, Any] = field(default_factory=dict)
    pontuacao: int | None = None
    aprovavel: bool | None = None
    decisao: str = ""
    motivo: str = ""

    def atende(self, criterio: str) -> bool:
        """Se a versão atende ao critério."""
        return next(resultado.atende for resultado in self.resultados if resultado.criterio == criterio)

    @property
    def nao_atendidos(self) -> list[str]:
        """Critérios não atendidos."""
        return [resultado.criterio for resultado in self.resultados if not resultado.atende]

    def para_dict(self) -> dict[str, Any]:
        """Dicionário serializável."""
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> Avaliacao:
        """Reconstrói a avaliação registrada."""
        valores: dict[str, Any] = dict(dados)
        valores["resultados"] = [ResultadoCriterio(**item) for item in valores.get("resultados", [])]
        return cls(**valores)


@dataclass
class Iteracao:
    """Uma volta do ciclo: versão produzida, avaliação e decisão."""

    numero: int
    papel: str  # "geracao" ou "refinamento"
    resposta: str
    avaliacao: dict[str, Any] | None
    decisao: str
    motivo: str


@dataclass
class Execucao:
    """Registro de um caso numa condição: iterações, resposta final, situação e consumo."""

    identificador: str
    caso: str
    condicao: str  # "simples" ou "reflexao"
    repeticao: int
    data: str
    parametros: dict[str, Any]
    relato: str
    iteracoes: list[Iteracao] = field(default_factory=list)
    resposta_final: str | None = None
    status_final: str | None = None
    motivo_final: str | None = None
    avaliacao_final: dict[str, Any] | None = None
    consumo_sistema: dict[str, Any] = field(default_factory=dict)
    consumo_medicao: dict[str, Any] = field(default_factory=dict)
    duracao_s: float = 0.0
    erro: str | None = None

    def para_dict(self) -> dict[str, Any]:
        """Dicionário serializável (uma linha do JSONL)."""
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict[str, Any]) -> Execucao:
        """Reconstrói a execução a partir de uma linha do JSONL."""
        campos: set[str] = set(cls.__dataclass_fields__)
        valores: dict[str, Any] = {chave: valor for chave, valor in dados.items() if chave in campos}
        valores["iteracoes"] = [Iteracao(**item) for item in valores.get("iteracoes", [])]
        return cls(**valores)
