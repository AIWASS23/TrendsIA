"""Montagem dos prompts dos três papéis (gerador, avaliador, refinador).

Cada papel tem seu prompt de sistema; todos recebem a mesma política e o
mesmo formato. Os dados variáveis (relato, orientação, diagnóstico) vão na
mensagem do usuário, entre tags, separados das instruções.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from reflexao.erros import ErroConfiguracao


class Prompts:
    """Lê `prompts/*.md` e monta as mensagens de cada papel."""

    def __init__(self, pasta: Path, substituicoes: dict[str, Path] | None = None) -> None:
        """Guarda a pasta dos prompts e, opcionalmente, arquivos que substituem o prompt de um papel."""
        self.pasta: Path = pasta
        self.substituicoes: dict[str, Path] = dict(substituicoes or {})

    def ler(self, nome: str) -> str:
        """Conteúdo de `prompts/<nome>.md` (ou do arquivo que o substitui)."""
        caminho: Path = self.substituicoes.get(nome, self.pasta / f"{nome}.md")
        try:
            return caminho.read_text(encoding="utf-8").strip()
        except OSError:
            raise ErroConfiguracao(f"Arquivo de prompt inexistente: {caminho}.") from None

    def sistema(self, papel: str) -> str:
        """Prompt de sistema de um papel: instruções do papel + política + formato."""
        return f"{self.ler(papel)}\n\n{self.ler('politica')}\n\n{self.ler('formato')}\n"

    def hash(self, papel: str) -> str:
        """Hash curto do prompt de sistema, registrado nas execuções."""
        return hashlib.sha256(self.sistema(papel).encode("utf-8")).hexdigest()[:12]

    @staticmethod
    def mensagem_gerador(relato: str) -> str:
        """Mensagem do usuário para o gerador."""
        return f"<relato>\n{relato}\n</relato>"

    @staticmethod
    def mensagem_avaliador(relato: str, orientacao: str) -> str:
        """Mensagem do usuário para o avaliador."""
        return f"<relato>\n{relato}\n</relato>\n\n<orientacao>\n{orientacao}\n</orientacao>"

    @staticmethod
    def mensagem_refinador(relato: str, versao_atual: str, diagnostico: str) -> str:
        """Mensagem do usuário para o refinador: só a versão atual e o último diagnóstico."""
        return (
            f"<relato>\n{relato}\n</relato>\n\n<versao_atual>\n{versao_atual}\n</versao_atual>\n\n"
            f"<diagnostico>\n{diagnostico}\n</diagnostico>"
        )
