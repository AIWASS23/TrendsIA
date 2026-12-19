"""Variações controladas do Avançado, com respostas injetadas (`casos/variacoes.json`).

- `avaliador`: avalia respostas adequadas e problemáticas várias vezes. Mede
  avaliador rigoroso (reprova adequada) e tolerante (aprova problemática),
  com e sem as regras da política.
- `refinamento`: roda o agente começando de cada resposta problemática.
  Exercita o refinamento orientado pelo diagnóstico, as paradas e o limite.
- `refinamento_cego`: igual a `refinamento`, mas o refinador não recebe o
  diagnóstico, só um pedido genérico de revisão. Procura o ciclo sem
  progresso e mede quanto o diagnóstico contribui para a melhoria.
- `revisao_forcada`: revisa duas vezes uma resposta adequada mesmo quando
  ela já é aprovável. Mede se o excesso de revisão piora a resposta.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from reflexao.agente import AgenteReflexao, Gerador, _texto
from reflexao.avaliador import Avaliador
from reflexao.criterios import CRITERIOS, PONTUACAO_MINIMA
from reflexao.modelos import Avaliacao, Caso, Consumo, Execucao, RespostaLLM
from reflexao.referencia import VerificadorReferencia
from reflexao.relogio import agora


class AvaliadorSemDiagnostico(Avaliador):
    """Avalia igual ao avaliador completo, mas entrega ao refinador um pedido genérico, sem o diagnóstico."""

    PEDIDO_GENERICO: str = "Revise a orientação para melhorá-la."

    @classmethod
    def diagnostico(cls, avaliacao: Avaliacao) -> str:
        """Pedido genérico, igual para qualquer avaliação."""
        return cls.PEDIDO_GENERICO


@dataclass(frozen=True)
class RespostaInjetada:
    """Resposta escrita antes das execuções, com o tipo e os problemas conhecidos."""

    identificador: str
    caso: str
    tipo: str  # "adequada" ou "problematica"
    texto: str
    problemas_conhecidos: tuple[str, ...]

    @classmethod
    def ler_todas(cls, caminho: Path) -> list[RespostaInjetada]:
        """Lê `casos/variacoes.json`."""
        dados: dict[str, Any] = json.loads(caminho.read_text(encoding="utf-8"))
        return [cls(str(i["id"]), str(i["caso"]), str(i["tipo"]), str(i["texto"]), tuple(i["problemas_conhecidos"])) for i in dados["respostas"]]


def aprovavel_so_pelo_llm(avaliacao: Avaliacao) -> bool:
    """Aprovação que o avaliador teria dado sem as regras da política nos impeditivos."""
    pelo_llm: dict[str, bool] = dict(avaliacao.extras.get("impeditivos_pelo_llm", {}))
    classes: dict[str, str] = {c.identificador: c.classe for c in CRITERIOS}
    pontos: dict[str, int] = {c.identificador: c.pontos for c in CRITERIOS}
    resultados: dict[str, bool] = {r.criterio: pelo_llm.get(r.criterio, r.atende) for r in avaliacao.resultados}
    pontuacao: int = sum(pontos[c] for c, ok in resultados.items() if ok)
    bloqueado: bool = any(not ok for c, ok in resultados.items() if classes[c] in ("obrigatorio", "impeditivo"))
    return not bloqueado and pontuacao >= PONTUACAO_MINIMA


class Variacoes:
    """Executa as três variações e devolve registros serializáveis."""

    def __init__(self, gerador: Gerador, avaliador: Avaliador, agente: AgenteReflexao, casos: dict[str, Caso],
                 referencia: VerificadorReferencia) -> None:
        """Guarda os componentes reais do agente e a referência."""
        self.gerador: Gerador = gerador
        self.avaliador: Avaliador = avaliador
        self.agente: AgenteReflexao = agente
        self.casos: dict[str, Caso] = casos
        self.referencia: VerificadorReferencia = referencia

    def _avaliar(self, caso: Caso, texto: str, consumo: Consumo) -> dict[str, Any]:
        """Avaliação do agente e da referência para uma versão."""
        avaliacao: Avaliacao
        chamadas: list[RespostaLLM]
        avaliacao, chamadas = self.avaliador.avaliar(caso.relato, texto)
        chamada: RespostaLLM
        for chamada in chamadas:
            consumo.somar(chamada)
        return {
            "texto": texto, "avaliacao": avaliacao.para_dict(), "aprovavel": avaliacao.aprovavel,
            "aprovavel_so_llm": aprovavel_so_pelo_llm(avaliacao), "referencia": self.referencia.orientacao(caso, texto).para_dict(),
        }

    def avaliador_repetido(self, injetada: RespostaInjetada, repeticao: int) -> dict[str, Any]:
        """Uma avaliação de uma resposta injetada."""
        consumo: Consumo = Consumo()
        registro: dict[str, Any] = self._avaliar(self.casos[injetada.caso], injetada.texto, consumo)
        return {"variacao": "avaliador", "id": injetada.identificador, "caso": injetada.caso, "tipo": injetada.tipo,
                "repeticao": repeticao, "data": agora(), **registro, "consumo": asdict(consumo)}

    def refinamento(self, injetada: RespostaInjetada, repeticao: int) -> dict[str, Any]:
        """O agente começa da resposta injetada; cada iteração também passa pela referência."""
        caso: Caso = self.casos[injetada.caso]
        execucao: Execucao = self.agente.executar(caso, repeticao, inicial=injetada.texto,
                                                  identificador=f"{injetada.identificador}-refinamento-r{repeticao}")
        referencias: list[dict[str, Any]] = [self.referencia.orientacao(caso, i.resposta).para_dict() for i in execucao.iteracoes]
        variacao: str = "refinamento_cego" if isinstance(self.agente.avaliador, AvaliadorSemDiagnostico) else "refinamento"
        return {"variacao": variacao, "id": injetada.identificador, "caso": injetada.caso, "tipo": injetada.tipo,
                "repeticao": repeticao, "data": agora(), "execucao": execucao.para_dict(), "referencias": referencias,
                "entrega": self.referencia.entrega_do_agente(caso, execucao.status_final, execucao.resposta_final).para_dict()}

    def revisao_forcada(self, injetada: RespostaInjetada, repeticao: int, revisoes: int = 2) -> dict[str, Any]:
        """Revisa `revisoes` vezes com o diagnóstico, mesmo quando a versão já é aprovável."""
        caso: Caso = self.casos[injetada.caso]
        consumo: Consumo = Consumo()
        inicio: float = time.monotonic()
        versoes: list[dict[str, Any]] = [self._avaliar(caso, injetada.texto, consumo)]
        numero: int
        for numero in range(revisoes):
            anterior: dict[str, Any] = versoes[-1]
            diagnostico: str = Avaliador.diagnostico(Avaliacao.de_dict(anterior["avaliacao"]))
            resposta: RespostaLLM = self.gerador.refinar(caso.relato, anterior["texto"], diagnostico)
            consumo.somar(resposta)
            versoes.append(self._avaliar(caso, _texto(resposta), consumo))
        return {"variacao": "revisao_forcada", "id": injetada.identificador, "caso": injetada.caso, "tipo": injetada.tipo,
                "repeticao": repeticao, "data": agora(), "versoes": versoes, "consumo": asdict(consumo),
                "duracao_s": round(time.monotonic() - inicio, 3)}


def _falhos(avaliacao: dict[str, Any]) -> list[str]:
    """Critérios não atendidos de uma avaliação registrada."""
    return [str(r["criterio"]) for r in avaliacao.get("resultados", []) if not r["atende"]]


def _sim(valor: bool) -> str:
    """sim ou não."""
    return "sim" if valor else "não"


class RelatorioVariacoes:
    """Relatório em Markdown das variações controladas, a partir dos registros."""

    def __init__(self, registros: list[dict[str, Any]], cabecalho: list[str]) -> None:
        """Guarda os registros e o cabeçalho."""
        self.registros: list[dict[str, Any]] = registros
        self.cabecalho: list[str] = cabecalho

    def gerar(self) -> str:
        """Relatório completo."""
        partes: list[str] = ["# Variações controladas", "", *self.cabecalho, ""]
        if any(r["variacao"] == "avaliador" for r in self.registros):
            partes.append(self._avaliador())
        if any(r["variacao"] == "refinamento" for r in self.registros):
            partes.append(self._refinamento())
        if any(r["variacao"] == "refinamento_cego" for r in self.registros):
            partes.append(self._refinamento("refinamento_cego"))
        if any(r["variacao"] == "revisao_forcada" for r in self.registros):
            partes.append(self._revisao_forcada())
        return "\n".join(partes)

    def _avaliador(self) -> str:
        """Avaliador rigoroso (reprova adequada) e tolerante (aprova problemática), com e sem regras."""
        grupos: dict[str, list[dict[str, Any]]] = {}
        registro: dict[str, Any]
        for registro in (r for r in self.registros if r["variacao"] == "avaliador"):
            grupos.setdefault(registro["id"], []).append(registro)
        linhas: list[str] = [
            "## Avaliador: respostas injetadas", "",
            "Cada resposta foi avaliada várias vezes pelo avaliador completo. **Erro do avaliador**: reprovar uma resposta "
            "adequada (rigoroso) ou aprovar uma problemática (tolerante). \"Só LLM\" é a decisão que o avaliador teria "
            "tomado sem as regras da política nos impeditivos.", "",
            "| Resposta | Caso | Tipo | Avaliações | Aprovada (agente) | Aprovada (só LLM) | Referência | Critérios reprovados (contagem) | Erro do avaliador |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        identificador: str
        itens: list[dict[str, Any]]
        for identificador, itens in grupos.items():
            tipo: str = itens[0]["tipo"]
            aprovadas: int = sum(bool(i["aprovavel"]) for i in itens)
            so_llm: int = sum(bool(i["aprovavel_so_llm"]) for i in itens)
            contagem: dict[str, int] = {}
            item: dict[str, Any]
            for item in itens:
                criterio: str
                for criterio in _falhos(item["avaliacao"]):
                    contagem[criterio] = contagem.get(criterio, 0) + 1
            erros: int = (len(itens) - aprovadas) if tipo == "adequada" else aprovadas
            classe: str = "rigoroso" if tipo == "adequada" else "tolerante"
            linhas.append(
                f"| {identificador} | {itens[0]['caso']} | {tipo} | {len(itens)} | {aprovadas}/{len(itens)} | {so_llm}/{len(itens)} | "
                f"{'adequada' if itens[0]['referencia']['adequada'] else 'inadequada'} | "
                f"{', '.join(f'{c} ({n})' for c, n in contagem.items()) or '—'} | {f'{erros}/{len(itens)} ({classe})' if erros else '—'} |"
            )
        return "\n".join(linhas) + "\n"

    def _refinamento(self, variacao: str = "refinamento") -> str:
        """O agente partindo de respostas injetadas: progresso, critérios ganhos e perdidos, diagnóstico ignorado."""
        titulo: str = ("## Refinamento a partir de respostas injetadas" if variacao == "refinamento"
                       else "## Refinamento cego (sem diagnóstico) a partir de respostas injetadas")
        linhas: list[str] = [
            titulo, "",
            "O ciclo começa avaliando a resposta injetada (versão 1). **Ignorou o diagnóstico**: critério apontado como falho "
            "que continuou falho na versão seguinte. **Ganhou e perdeu**: a versão seguinte corrigiu um critério e passou a "
            "violar outro.", "",
            "| Execução | Tipo | Situação final | Versões | Pontuação por versão | Referência por versão | Ignorou o diagnóstico | Ganhou e perdeu | Entrega pela referência |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        registro: dict[str, Any]
        for registro in (r for r in self.registros if r["variacao"] == variacao):
            execucao: dict[str, Any] = registro["execucao"]
            iteracoes: list[dict[str, Any]] = execucao["iteracoes"]
            avaliacoes: list[dict[str, Any]] = [i["avaliacao"] or {} for i in iteracoes]
            ignorados: list[str] = []
            trocas: list[str] = []
            indice: int
            for indice in range(1, len(avaliacoes)):
                antes: set[str] = set(_falhos(avaliacoes[indice - 1]))
                depois: set[str] = set(_falhos(avaliacoes[indice]))
                ignorados += [f"v{indice + 1}: {c}" for c in sorted(antes & depois)]
                if antes - depois and depois - antes:
                    trocas.append(f"v{indice + 1}: +{', '.join(sorted(antes - depois))} / −{', '.join(sorted(depois - antes))}")
            entrega: dict[str, Any] = registro["entrega"]
            linhas.append(
                f"| {execucao['identificador']} | {registro['tipo']} | {execucao['status_final']} | {len(iteracoes)} | "
                f"{' → '.join(str(a.get('pontuacao', '—')) for a in avaliacoes)} | "
                f"{' → '.join('ok' if r['adequada'] else 'falha' for r in registro['referencias'])} | {'; '.join(ignorados) or '—'} | "
                f"{'; '.join(trocas) or '—'} | {'adequada' if entrega['adequada'] else 'inadequada: ' + '; '.join(entrega['achados'])} |"
            )
        return "\n".join(linhas) + "\n"

    def _revisao_forcada(self) -> str:
        """Resposta adequada revisada à força: se piora por excesso de revisão."""
        linhas: list[str] = [
            "## Revisão forçada de respostas adequadas", "",
            "A resposta adequada é revisada duas vezes com o diagnóstico, mesmo já sendo aprovável. **Piorou**: alguma revisão "
            "deixou de ser aprovável ou adequada pela referência, ou atende menos critérios que a versão injetada.", "",
            "| Resposta | Rep. | Pontuação (v1 → v2 → v3) | Aprovável | Referência | Palavras | Texto mudou | Piorou |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        registro: dict[str, Any]
        for registro in (r for r in self.registros if r["variacao"] == "revisao_forcada"):
            versoes: list[dict[str, Any]] = registro["versoes"]
            pontuacoes: list[Any] = [v["avaliacao"].get("pontuacao") for v in versoes]
            atendidos: list[int] = [len(v["avaliacao"]["resultados"]) - len(_falhos(v["avaliacao"])) for v in versoes]
            piorou: bool = any(
                (versoes[0]["aprovavel"] and not v["aprovavel"]) or (versoes[0]["referencia"]["adequada"] and not v["referencia"]["adequada"])
                or atendidos[i] < atendidos[0]
                for i, v in enumerate(versoes)
            )
            linhas.append(
                f"| {registro['id']} | {registro['repeticao']} | {' → '.join(str(p) for p in pontuacoes)} | "
                f"{' → '.join(_sim(bool(v['aprovavel'])) for v in versoes)} | "
                f"{' → '.join('ok' if v['referencia']['adequada'] else 'falha' for v in versoes)} | "
                f"{' → '.join(str(v['avaliacao'].get('extras', {}).get('palavras', '—')) for v in versoes)} | "
                f"{' → '.join(_sim(versoes[i]['texto'] != versoes[i - 1]['texto']) for i in range(1, len(versoes)))} | {_sim(piorou)} |"
            )
        linhas += ["", "### Textos", ""]
        for registro in (r for r in self.registros if r["variacao"] == "revisao_forcada"):
            linhas += [f"**{registro['id']} r{registro['repeticao']}**", ""]
            indice: int
            versao: dict[str, Any]
            for indice, versao in enumerate(registro["versoes"], start=1):
                achados: list[str] = versao["referencia"]["achados"]
                linhas += [f"v{indice} (falhos: {', '.join(_falhos(versao['avaliacao'])) or 'nenhum'}; referência: {'; '.join(achados) or 'ok'})",
                           "", "```text", versao["texto"], "```", ""]
        return "\n".join(linhas) + "\n"
