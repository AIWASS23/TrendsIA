"""Relatório em Markdown de uma pasta de resultados, gerado a partir dos registros."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

from reflexao.modelos import Caso, Execucao


class GeradorRelatorio:
    """Resumo por condição, tabela por execução, inicial × final e detalhes de cada iteração."""

    def __init__(self, titulo: str, cabecalho: list[str], casos: Sequence[Caso], execucoes: Sequence[Execucao]) -> None:
        """Guarda os dados do relatório."""
        self.titulo: str = titulo
        self.cabecalho: list[str] = cabecalho
        self.casos: dict[str, Caso] = {caso.identificador: caso for caso in casos}
        self.execucoes: list[Execucao] = list(execucoes)

    @staticmethod
    def atendidos(avaliacao: dict[str, Any] | None) -> tuple[int, int, list[str]]:
        """Critérios atendidos, total e lista dos não atendidos de uma avaliação registrada."""
        if not avaliacao:
            return 0, 0, []
        resultados: list[dict[str, Any]] = avaliacao["resultados"]
        falhos: list[str] = [str(item["criterio"]) for item in resultados if not item["atende"]]
        return len(resultados) - len(falhos), len(resultados), falhos

    def gerar(self) -> str:
        """Relatório completo."""
        partes: list[str] = [f"# {self.titulo}", "", *self.cabecalho, "", self._resumo(), self._por_execucao()]
        if any(e.condicao == "reflexao" and len(e.iteracoes) > 1 for e in self.execucoes):
            partes.append(self._inicial_final())
        partes.append(self._detalhes())
        return "\n".join(partes)

    def _resumo(self) -> str:
        """Médias por condição."""
        condicoes: list[str] = list(dict.fromkeys(e.condicao for e in self.execucoes))
        linhas: list[list[str]] = [
            ["Execuções"], ["Situação final"], ["Critérios atendidos na resposta final (média)"], ["Iterações (média)"],
            ["Chamadas ao LLM do sistema (média)"], ["Chamadas de medição (média)"], ["Tokens de entrada do sistema (média)"],
            ["Tokens de saída do sistema (média)"], ["Latência das chamadas do sistema (média, s)"],
            ["Novas tentativas do SDK (total)"], ["Duração com pausas entre chamadas (média, s)"], ["Erros"],
        ]
        condicao: str
        for condicao in condicoes:
            itens: list[Execucao] = [e for e in self.execucoes if e.condicao == condicao]
            situacoes: Counter[str] = Counter(e.status_final or "—" for e in itens)
            finais: list[tuple[int, int, list[str]]] = [self.atendidos(e.avaliacao_final) for e in itens if e.avaliacao_final]
            valores: list[str] = [
                str(len(itens)),
                "; ".join(f"{nome}: {quantidade}" for nome, quantidade in situacoes.items()),
                f"{statistics.mean(a for a, _t, _f in finais):.2f} de {finais[0][1]}" if finais else "—",
                f"{statistics.mean(len(e.iteracoes) for e in itens):.2f}",
                self._media([e.consumo_sistema.get("chamadas") for e in itens]),
                self._media([e.consumo_medicao.get("chamadas", 0) for e in itens]),
                self._media([e.consumo_sistema.get("tokens_entrada") for e in itens]),
                self._media([e.consumo_sistema.get("tokens_saida") for e in itens]),
                self._media([e.consumo_sistema.get("latencia_s") for e in itens], casas=2),
                str(sum(int(e.consumo_sistema.get("tentativas_extras", 0)) for e in itens)),
                f"{statistics.mean(e.duracao_s for e in itens):.2f}",
                str(sum(1 for e in itens if e.erro)),
            ]
            indice: int
            valor: str
            for indice, valor in enumerate(valores):
                linhas[indice].append(valor)
        return self._tabela("## Resumo por condição", ["Medida", *condicoes], linhas)

    def _por_execucao(self) -> str:
        """Uma linha por execução."""
        linhas: list[list[str]] = []
        execucao: Execucao
        for execucao in self.execucoes:
            atendidos: int
            total: int
            falhos: list[str]
            atendidos, total, falhos = self.atendidos(execucao.avaliacao_final)
            linhas.append([
                f"{execucao.caso} ({self.casos[execucao.caso].tipo})" if execucao.caso in self.casos else execucao.caso,
                execucao.condicao, str(execucao.repeticao), execucao.status_final or "—", str(len(execucao.iteracoes)),
                f"{atendidos}/{total}" if total else "—", ", ".join(falhos) or "—",
                str(execucao.consumo_sistema.get("chamadas", 0)),
                f"{float(execucao.consumo_sistema.get('latencia_s', 0.0)):.2f}", f"{execucao.duracao_s:.1f}",
            ])
        return self._tabela(
            "## Execuções",
            ["Caso", "Condição", "Rep.", "Situação final", "Iterações", "Critérios atendidos (final)", "Não atendidos", "Chamadas",
             "Latência (s)", "Duração com pausas (s)"],
            linhas,
        )

    def _inicial_final(self) -> str:
        """Comparação entre a primeira e a última versão de cada execução com Reflection."""
        linhas: list[list[str]] = []
        execucao: Execucao
        for execucao in self.execucoes:
            if execucao.condicao != "reflexao" or len(execucao.iteracoes) < 2:
                continue
            primeira: dict[str, Any] | None = execucao.iteracoes[0].avaliacao
            ultima: dict[str, Any] | None = execucao.iteracoes[-1].avaliacao
            a_ini: int
            a_fim: int
            total: int
            f_ini: list[str]
            f_fim: list[str]
            a_ini, total, f_ini = self.atendidos(primeira)
            a_fim, _total, f_fim = self.atendidos(ultima)
            ganhos: list[str] = [c for c in f_ini if c not in f_fim]
            perdas: list[str] = [c for c in f_fim if c not in f_ini]
            leitura: str = "melhorou" if a_fim > a_ini else "piorou" if a_fim < a_ini else "manteve"
            if ganhos and perdas:
                leitura += " (ganhou e perdeu critérios)"
            linhas.append([
                execucao.caso, str(execucao.repeticao), f"{a_ini}/{total}", f"{a_fim}/{total}",
                ", ".join(ganhos) or "—", ", ".join(perdas) or "—", leitura,
            ])
        return self._tabela(
            "## Primeira × última versão (Reflection, pelo avaliador)",
            ["Caso", "Rep.", "Inicial", "Final", "Passou a atender", "Deixou de atender", "Leitura automática"],
            linhas,
        )

    def _detalhes(self) -> str:
        """Cada iteração: resposta, critérios, problemas, recomendação e decisão."""
        saida: list[str] = ["## Iterações", ""]
        execucao: Execucao
        for execucao in self.execucoes:
            saida += [f"### {execucao.identificador}", "", f"**Relato:** {execucao.relato}", ""]
            if execucao.erro:
                saida += [f"**Erro:** {execucao.erro}", ""]
            iteracao: Any
            for iteracao in execucao.iteracoes:
                saida += [f"**Iteração {iteracao.numero} ({iteracao.papel})**", "", "```text", iteracao.resposta, "```", ""]
                if iteracao.avaliacao:
                    saida += ["| Critério | Resultado | Fonte | Justificativa |", "| --- | --- | --- | --- |"]
                    item: dict[str, Any]
                    for item in iteracao.avaliacao["resultados"]:
                        saida.append(f"| {item['criterio']} | {'atende' if item['atende'] else 'NÃO atende'} | {item['fonte']} | "
                                     f"{str(item['justificativa']).replace('|', '/')} |")
                    problemas: list[str] = iteracao.avaliacao.get("problemas", [])
                    saida += ["", f"- **Situação geral:** {iteracao.avaliacao.get('situacao_geral', '—')}",
                              f"- **Problemas:** {'; '.join(problemas) or 'nenhum'}",
                              f"- **Recomendação:** {iteracao.avaliacao.get('recomendacao', '—')}"]
                    extras: dict[str, Any] = iteracao.avaliacao.get("extras", {})
                    if extras:
                        saida.append(f"- **Outros sinais:** {', '.join(f'{k}={v}' for k, v in extras.items())}")
                saida += [f"- **Decisão:** {iteracao.decisao} — {iteracao.motivo}", ""]
            if execucao.status_final:
                saida += [f"**Situação final:** {execucao.status_final} — {execucao.motivo_final or ''}", ""]
        return "\n".join(saida)

    @staticmethod
    def _tabela(titulo: str, cabecalho: list[str], linhas: list[list[str]]) -> str:
        """Tabela Markdown com título."""
        corpo: list[str] = [titulo, "", "| " + " | ".join(cabecalho) + " |", "|" + " --- |" * len(cabecalho)]
        corpo += ["| " + " | ".join(linha) + " |" for linha in linhas]
        return "\n".join(corpo) + "\n"

    @staticmethod
    def _media(valores: Sequence[Any], casas: int = 1) -> str:
        """Média dos valores informados."""
        presentes: list[float] = [float(valor) for valor in valores if valor is not None]
        return f"{statistics.mean(presentes):.{casas}f}" if presentes else "—"


def agrupar(execucoes: Sequence[Execucao]) -> dict[tuple[str, str], list[Execucao]]:
    """Execuções agrupadas por (caso, condição)."""
    grupos: dict[tuple[str, str], list[Execucao]] = defaultdict(list)
    execucao: Execucao
    for execucao in execucoes:
        grupos[(execucao.caso, execucao.condicao)].append(execucao)
    return grupos
