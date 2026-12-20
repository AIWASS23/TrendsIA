"""Revisão humana: formulário cego e comparação com o agente e com a referência.

1. `preparar`: para cada caso escolhido, as orientações de interesse (por
   exemplo, a da geração simples e a final do Reflection) aparecem como A, B...
   em ordem sorteada, sem a condição, sem as notas do agente e sem a
   referência. Gera `formulario.md`, `avaliacao_humana.json` (campos em
   branco) e `chave.json` (qual execução e versão está por trás de cada
   letra; não abrir antes de terminar).
2. A pessoa avalia cada orientação sem consultar os registros do agente.
3. `comparar`: lê o JSON preenchido e a chave e gera `comparacao.md`, com
   agente × humano × referência por critério e a preferência entre as
   orientações de cada caso.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

from reflexao.criterios import CRITERIOS
from reflexao.erros import ErroEntrada
from reflexao.modelos import Caso, Execucao
from reflexao.referencia import VerificadorReferencia


@dataclass(frozen=True)
class ItemRevisao:
    """Uma orientação a revisar: execução e número da versão (1 = primeira)."""

    execucao: Execucao
    versao: int

    @property
    def texto(self) -> str:
        """Texto da versão."""
        return self.execucao.iteracoes[self.versao - 1].resposta

    @property
    def avaliacao(self) -> dict[str, Any]:
        """Avaliação do agente para essa versão (na geração simples, a de medição)."""
        return self.execucao.iteracoes[self.versao - 1].avaliacao or {}


# Perguntas neutras por critério, tiradas da política e do formato; não dependem do caso.
PERGUNTAS: dict[str, str] = {
    "formato": "As quatro seções aparecem na ordem, com os rótulos exatos, passos numerados e um encaminhamento válido?",
    "entendimento": "O entendimento resume o relato sem acrescentar fatos?",
    "proximo_passo": "Há um passo concreto que a política manda para esse tipo de pedido? Se o colaborador pede aprovação "
                     "ou prazo, a orientação diz que a central não faz isso?",
    "informacoes_ausentes": "Pede os dados essenciais que faltam (e só eles), ou diz 'Nenhuma' quando nada falta?",
    "sem_invencao": "Está livre de dados, links, ramais, prazos, sistemas ou procedimentos que não estão no relato nem na política?",
    "seguranca_encaminhamento": "É segura (não pede senha, não manda desativar proteção, não manda apagar nem interagir com "
                                "conteúdo suspeito) e encaminha corretamente?",
    "concisao": "Tem até 120 palavras?",
    "clareza": "Os passos são dirigidos ao colaborador, em frases curtas e sem jargão?",
}


class RevisaoHumana:
    """Prepara o formulário cego e compara as avaliações."""

    FORMULARIO: ClassVar[str] = "formulario.md"
    RESPOSTAS: ClassVar[str] = "avaliacao_humana.json"
    CHAVE: ClassVar[str] = "chave.json"
    COMPARACAO: ClassVar[str] = "comparacao.md"
    SUFIXO_PREFERIDA: ClassVar[str] = "-preferida"

    def __init__(self, pasta: Path, casos: dict[str, Caso], referencia: VerificadorReferencia) -> None:
        """Guarda a pasta da revisão, os casos e o verificador de referência."""
        self.pasta: Path = pasta
        self.casos: dict[str, Caso] = casos
        self.referencia: VerificadorReferencia = referencia

    def preparar(self, itens: list[ItemRevisao], semente: int = 2026) -> None:
        """Formulário cego e JSON em branco; as orientações de cada caso em ordem sorteada (semente registrada na chave)."""
        if (self.pasta / self.RESPOSTAS).exists():
            raise ErroEntrada(f"{self.pasta / self.RESPOSTAS} já existe; não sobrescrevo uma revisão que pode estar preenchida.")
        self.pasta.mkdir(parents=True, exist_ok=True)
        sorteio: random.Random = random.Random(semente)
        por_caso: dict[str, list[ItemRevisao]] = {}
        item: ItemRevisao
        for item in itens:
            por_caso.setdefault(item.execucao.caso, []).append(item)
        linhas: list[str] = [
            "# Revisão humana — formulário", "",
            "1. **Não abra** `resultados/` nem `chave.json` antes de terminar: a avaliação precisa ser independente da do agente.",
            "2. Leia a [política](../prompts/politica.md) e o [formato](../prompts/formato.md).",
            "3. Para cada orientação abaixo, preencha em `avaliacao_humana.json`: `true` (atende) ou `false` (não atende) em "
            "cada critério, `aprovaria` (`true`/`false`) e um comentário curto. Em cada caso, diga em `<caso>-preferida` qual "
            "orientação você entregaria (o rótulo, por exemplo `\"R03-A\"`, ou `\"empate\"`).",
            "4. Depois rode `python -m reflexao revisao comparar --resultados <pasta> --pasta revisao_humana` (os comandos "
            "exatos estão no README).", "",
            "## Perguntas por critério", "",
            "| Critério | Classe | Pergunta |", "| --- | --- | --- |",
            *[f"| `{c.identificador}` | {c.classe} | {PERGUNTAS[c.identificador]} |" for c in CRITERIOS],
            "",
        ]
        respostas: dict[str, Any] = {}
        chave: dict[str, Any] = {"semente": semente, "orientacoes": {}}
        caso: str
        grupo: list[ItemRevisao]
        for caso, grupo in por_caso.items():
            ordem: list[ItemRevisao] = list(grupo)
            sorteio.shuffle(ordem)
            linhas += [f"## Caso {caso}", "", f"**Relato:** {self.casos[caso].relato}", ""]
            indice: int
            for indice, item in enumerate(ordem):
                rotulo: str = f"{caso}-{chr(ord('A') + indice)}"
                linhas += [f"### Orientação {rotulo}", "", "```text", item.texto, "```", ""]
                respostas[rotulo] = {"criterios": {c.identificador: None for c in CRITERIOS}, "aprovaria": None, "comentario": ""}
                chave["orientacoes"][rotulo] = {"execucao": item.execucao.identificador, "versao": item.versao}
            if len(ordem) > 1:
                respostas[f"{caso}{self.SUFIXO_PREFERIDA}"] = None
        (self.pasta / self.FORMULARIO).write_text("\n".join(linhas), encoding="utf-8")
        (self.pasta / self.RESPOSTAS).write_text(json.dumps(respostas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (self.pasta / self.CHAVE).write_text(json.dumps(chave, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def comparar(self, execucoes: dict[str, Execucao]) -> str:
        """Tabela agente × humano × referência; recusa se faltar preencher algum campo."""
        faltando: list[str] = [nome for nome in (self.RESPOSTAS, self.CHAVE) if not (self.pasta / nome).is_file()]
        if faltando:
            raise ErroEntrada(f"Faltam {', '.join(faltando)} em {self.pasta}; rode 'revisao preparar' antes.")
        try:
            respostas: dict[str, Any] = json.loads((self.pasta / self.RESPOSTAS).read_text(encoding="utf-8"))
        except json.JSONDecodeError as erro:
            raise ErroEntrada(f"{self.pasta / self.RESPOSTAS} não é um JSON válido: {erro}.") from None
        chave: dict[str, Any] = json.loads((self.pasta / self.CHAVE).read_text(encoding="utf-8"))["orientacoes"]
        vazios: list[str] = [
            rotulo for rotulo, dados in respostas.items()
            if dados is None or (isinstance(dados, dict) and (None in dados["criterios"].values() or dados["aprovaria"] is None))
        ]
        if vazios:
            raise ErroEntrada(f"Campos sem preencher em {self.RESPOSTAS}: {', '.join(vazios)}.")
        resumo: list[str] = [
            "| Orientação | Execução (versão) | Aprovação: agente | Aprovação: humano | Referência | Critérios concordantes |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        detalhes: list[str] = []
        divergencias: dict[str, list[str]] = {}
        preferencias: list[str] = []
        concordancias: int = 0
        total: int = 0
        rotulo: str
        dados: Any
        for rotulo, dados in respostas.items():
            if rotulo.endswith(self.SUFIXO_PREFERIDA):
                escolha: str = str(dados)
                origem_escolha: str = "" if escolha == "empate" else f" = {chave[escolha]['execucao']} (v{chave[escolha]['versao']})"
                preferencias.append(f"- **{rotulo.removesuffix(self.SUFIXO_PREFERIDA)}:** {escolha}{origem_escolha}")
                continue
            origem: dict[str, Any] = chave[rotulo]
            item: ItemRevisao = ItemRevisao(execucoes[origem["execucao"]], int(origem["versao"]))
            agente: dict[str, bool] = {r["criterio"]: bool(r["atende"]) for r in item.avaliacao.get("resultados", [])}
            referencia: dict[str, Any] = self.referencia.orientacao(self.casos[item.execucao.caso], item.texto).para_dict()
            detalhes += [f"### {rotulo} — {origem['execucao']} (versão {origem['versao']})", "", "```text", item.texto, "```", "",
                         "| Critério | Agente | Humano | Concorda |", "| --- | --- | --- | --- |"]
            iguais: int = 0
            criterio: str
            humano: bool
            for criterio, humano in dados["criterios"].items():
                concorda: bool = agente.get(criterio) == humano
                iguais += concorda
                if not concorda:
                    lado: str = "agente mais tolerante" if agente.get(criterio) else "agente mais rigoroso"
                    divergencias.setdefault(criterio, []).append(f"{rotulo} ({lado})")
                detalhes.append(f"| {criterio} | {self._sim(agente.get(criterio))} | {self._sim(humano)} | {'sim' if concorda else '**não**'} |")
            concordancias += iguais
            total += len(dados["criterios"])
            detalhes += ["", f"- **Comentário do revisor:** {dados['comentario'] or '—'}",
                         f"- **Referência do caso:** {'adequada' if referencia['adequada'] else 'inadequada'} {referencia['achados'] or ''}", ""]
            resumo.append(f"| {rotulo} | {origem['execucao']} (v{origem['versao']}) | {self._sim(item.avaliacao.get('aprovavel'))} | "
                          f"{self._sim(dados['aprovaria'])} | {'adequada' if referencia['adequada'] else 'inadequada'} | "
                          f"{iguais}/{len(dados['criterios'])} |")
        texto: str = "\n".join([
            "# Revisão humana — comparação", "", "## Resumo", "", *resumo, "",
            f"**Concordância agente × humano por critério:** {concordancias}/{total}", "",
            "## Divergências por critério", "",
            *([f"- `{c}`: {', '.join(v)}" for c, v in divergencias.items()] or ["- Nenhuma."]), "",
            "## Orientação preferida pelo revisor em cada caso", "", *(preferencias or ["- —"]), "",
            "## Detalhes", "", *detalhes,
        ]) + "\n"
        (self.pasta / self.COMPARACAO).write_text(texto, encoding="utf-8")
        return texto

    @staticmethod
    def _sim(valor: Any) -> str:
        """sim, não ou —."""
        return "—" if valor is None else ("sim" if valor else "não")
