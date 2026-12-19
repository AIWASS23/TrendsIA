"""Linha de comando.

Exemplos (na pasta p3a-1-reflection/):
    python -m reflexao perguntar "Esqueci minha senha e minha conta foi bloqueada."
    python -m reflexao executar --condicoes simples reflexao --casos R01 R02 --saida resultados/meu_teste
    python -m reflexao relatorio resultados/basico
    python -m reflexao variacoes --tipo avaliador --repeticoes 3 --saida resultados/meu_teste_avaliador
    python -m reflexao revisao preparar --resultados resultados/avancado/protocolo --execucoes R03-simples-r1 R03-reflexao-r1:2 --pasta revisao_humana
    python -m reflexao revisao comparar --resultados resultados/avancado/protocolo --pasta revisao_humana
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any, ClassVar

from reflexao.agente import AgenteReflexao, AgenteReflexaoBasico, ControleParada, GeracaoSimples, Gerador
from reflexao.ambiente import Ambiente
from reflexao.avaliador import Avaliador, AvaliadorBasico
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroEntrada, ErroReflexao
from reflexao.experimento import ErroExperimento, Executor, Experimento, Metadados, RegistroJSONL
from reflexao.llm import ClienteGemini
from reflexao.modelos import Caso, Execucao, RepositorioCasos
from reflexao.prompts import Prompts
from reflexao.referencia import VerificadorReferencia
from reflexao.relatorio import ConsistenciaAvaliador, GeradorRelatorio
from reflexao.relogio import agora
from reflexao.revisao_humana import ItemRevisao, RevisaoHumana
from reflexao.variacoes import AvaliadorSemDiagnostico, RelatorioVariacoes, RespostaInjetada, Variacoes


class AplicacaoCLI:
    """Interpreta os argumentos e executa os comandos."""

    RAIZ: ClassVar[Path] = Path(__file__).resolve().parent.parent
    NIVEL: ClassVar[str] = "avancado"
    PARADA: ClassVar[str] = ("relato insuficiente → solicitar informações; fora do escopo → encaminhar; aprovável → aprovar; "
                             "limite → interromper; sem progresso → interromper; senão → revisar")
    EXECUCOES: ClassVar[str] = "execucoes.jsonl"
    METADADOS: ClassVar[str] = "metadados.json"
    RELATORIO: ClassVar[str] = "relatorio.md"
    LIMITE_RELATO: ClassVar[int] = 1000

    def __init__(self) -> None:
        """Monta o parser."""
        self.parser: argparse.ArgumentParser = self._criar_parser()

    def _criar_parser(self) -> argparse.ArgumentParser:
        """Define comandos e opções."""
        parser: argparse.ArgumentParser = argparse.ArgumentParser(
            prog="reflexao", description="Orientações da central de atendimento interno (fictícia) com e sem Reflection."
        )
        parser.add_argument("--env", type=Path, default=Path(".env"), help="arquivo .env com a chave (padrão: .env)")
        parser.add_argument("-v", "--verbose", action="store_true", help="mostra as novas tentativas do SDK")
        sub: argparse._SubParsersAction[argparse.ArgumentParser] = parser.add_subparsers(dest="comando", required=True)

        perguntar: argparse.ArgumentParser = sub.add_parser("perguntar", help="roda o agente para um relato")
        perguntar.add_argument("relato", help="texto do relato (fictício)")
        perguntar.add_argument("--condicao", choices=("simples", "reflexao"), default="reflexao")
        perguntar.add_argument("--agente", choices=("iterativo", "basico"), default="iterativo", help="basico: ciclo único do nível Básico")
        perguntar.add_argument("--max-avaliacoes", type=int, default=ControleParada.MAX_AVALIACOES)

        executar: argparse.ArgumentParser = sub.add_parser("executar", help="roda os casos nas condições")
        executar.add_argument("--condicoes", nargs="+", choices=("simples", "reflexao"), default=["simples", "reflexao"])
        executar.add_argument("--casos", nargs="*", help="identificadores dos casos (padrão: todos)")
        executar.add_argument("--repeticoes", type=int, default=1)
        executar.add_argument("--saida", type=Path, required=True, help="pasta dos resultados")
        executar.add_argument("--agente", choices=("iterativo", "basico"), default="iterativo", help="basico: ciclo único do nível Básico")
        executar.add_argument("--max-avaliacoes", type=int, default=ControleParada.MAX_AVALIACOES,
                              help=f"limite de segurança (padrão: {ControleParada.MAX_AVALIACOES})")
        executar.add_argument("--prompt-gerador", type=Path, help="arquivo que substitui prompts/gerador.md (variação do Avançado)")

        relatorio: argparse.ArgumentParser = sub.add_parser("relatorio", help="refaz o relatório de uma pasta de resultados")
        relatorio.add_argument("pasta", type=Path)

        variacoes: argparse.ArgumentParser = sub.add_parser("variacoes", help="variações controladas com respostas injetadas")
        variacoes.add_argument("--tipo", choices=("avaliador", "refinamento", "refinamento_cego", "revisao_forcada"), required=True)
        variacoes.add_argument("--respostas", nargs="*", help="identificadores em casos/variacoes.json (padrão: as do tipo)")
        variacoes.add_argument("--repeticoes", type=int, default=1)
        variacoes.add_argument("--max-avaliacoes", type=int, default=ControleParada.MAX_AVALIACOES)
        variacoes.add_argument("--saida", type=Path, required=True)

        consistencia: argparse.ArgumentParser = sub.add_parser("consistencia", help="veredito do avaliador em textos idênticos")
        consistencia.add_argument("pastas", nargs="+", type=Path, help="pastas com execucoes.jsonl")
        consistencia.add_argument("--saida", type=Path, required=True, help="arquivo Markdown")

        revisao: argparse.ArgumentParser = sub.add_parser("revisao", help="revisão humana: formulário cego e comparação")
        revisao.add_argument("acao", choices=("preparar", "comparar"))
        revisao.add_argument("--resultados", type=Path, required=True, help="pasta com execucoes.jsonl")
        revisao.add_argument("--execucoes", nargs="*", help="preparar: execuções a revisar, como ID ou ID:versão (padrão: última versão)")
        revisao.add_argument("--pasta", type=Path, default=Path("revisao_humana"))
        return parser

    def executar(self, argv: list[str] | None = None) -> int:
        """Ponto de entrada; devolve o código de saída."""
        args: argparse.Namespace = self.parser.parse_args(argv)
        self._configurar_registros(args.verbose)
        try:
            if args.comando == "perguntar":
                return self._perguntar(args)
            if args.comando == "executar":
                return self._executar(args)
            if args.comando == "variacoes":
                return self._variacoes(args)
            if args.comando == "revisao":
                return self._revisao(args)
            if args.comando == "consistencia":
                return self._consistencia(args)
            return self._relatorio(args.pasta)
        except ErroReflexao as erro:
            print(f"Erro: {erro}", file=sys.stderr)
            return erro.codigo_saida
        except ErroExperimento as erro:
            print(f"Erro: {erro} As execuções concluídas ficaram registradas.", file=sys.stderr)
            return 4
        except KeyboardInterrupt:
            print("\nInterrompido. As execuções concluídas ficaram registradas.", file=sys.stderr)
            return 130

    @staticmethod
    def _configurar_registros(verbose: bool) -> None:
        """Mensagens do SDK só aparecem com --verbose."""
        manipulador: logging.Handler = logging.StreamHandler(sys.stderr)
        manipulador.setLevel(logging.INFO if verbose else logging.WARNING)
        manipulador.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%H:%M:%S"))
        logging.basicConfig(level=logging.WARNING, handlers=[manipulador])

    def _montar(self, env: Path, agente: str, max_avaliacoes: int, prompt_gerador: Path | None = None,
                cego: bool = False) -> tuple[ConfiguracaoModelo, Prompts, dict[str, Executor], AvaliadorBasico]:
        """Configuração, prompts e as duas condições, com o mesmo modelo, os mesmos parâmetros e o mesmo avaliador."""
        configuracao: ConfiguracaoModelo = ConfiguracaoModelo.ler(self.RAIZ / "configs" / "modelo.json")
        if prompt_gerador is not None and not prompt_gerador.is_file():
            raise ErroEntrada(f"Prompt do gerador inexistente: {prompt_gerador}.")
        prompts: Prompts = Prompts(self.RAIZ / "prompts", {"gerador": prompt_gerador} if prompt_gerador else None)
        cliente: ClienteGemini = ClienteGemini(Ambiente.carregar(env), configuracao)
        gerador: Gerador = Gerador(cliente, prompts)
        avaliador: AvaliadorBasico = (
            AvaliadorBasico(cliente, prompts) if agente == "basico" else AvaliadorSemDiagnostico(cliente, prompts) if cego
            else Avaliador(cliente, prompts)
        )
        reflexao: Executor = (
            AgenteReflexaoBasico(gerador, avaliador, configuracao) if agente == "basico"
            else AgenteReflexao(gerador, avaliador, configuracao, ControleParada(max_avaliacoes))
        )
        executores: dict[str, Executor] = {"simples": GeracaoSimples(gerador, avaliador, configuracao), "reflexao": reflexao}
        return configuracao, prompts, executores, avaliador

    def _perguntar(self, args: argparse.Namespace) -> int:
        """Roda um relato e mostra cada iteração."""
        relato: str = " ".join(args.relato.split())
        if not relato:
            raise ErroEntrada("O relato está vazio.")
        if len(relato) > self.LIMITE_RELATO:
            raise ErroEntrada(f"O relato tem {len(relato)} caracteres; o limite é {self.LIMITE_RELATO}.")
        executores: dict[str, Executor] = self._montar(args.env, args.agente, args.max_avaliacoes)[2]
        caso: Caso = Caso("manual", "manual", "manual", relato, "—", (), (), (), "")
        execucao: Execucao = executores[args.condicao].executar(caso)
        cabecalho: list[str] = [f"- **Condição:** {args.condicao}", f"- **Data:** {execucao.data}"]
        print(GeradorRelatorio("Execução", cabecalho, [caso], [execucao]).gerar())
        if execucao.erro:
            print(f"Erro: {execucao.erro} A execução não pôde ser concluída.", file=sys.stderr)
            return 4
        return 0

    def _executar(self, args: argparse.Namespace) -> int:
        """Roda o experimento e gera o relatório."""
        pasta: Path = args.saida
        if (pasta / self.EXECUCOES).exists():
            raise ErroEntrada(f"{pasta / self.EXECUCOES} já existe. Use outra pasta para não misturar experimentos.")
        casos: list[Caso] = RepositorioCasos(self.RAIZ / "casos" / "casos.json").selecionar(args.casos)
        configuracao: ConfiguracaoModelo
        prompts: Prompts
        todos: dict[str, Executor]
        avaliador: AvaliadorBasico
        configuracao, prompts, todos, avaliador = self._montar(args.env, args.agente, args.max_avaliacoes, args.prompt_gerador)
        executores: dict[str, Executor] = {nome: todos[nome] for nome in args.condicoes}
        agente: dict[str, object] = (
            {"tipo": "basico", "revisoes": 1, "parada": "fixa: uma revisão (nível Básico)"} if args.agente == "basico" else
            {"tipo": "iterativo", "max_avaliacoes": args.max_avaliacoes, "pontuacao_minima": 9, "parada": self.PARADA}
        )
        if args.prompt_gerador:
            agente["prompt_gerador"] = str(args.prompt_gerador)
        metadados: Metadados = Metadados(
            inicio=agora(), nivel="basico" if args.agente == "basico" else self.NIVEL, condicoes=list(args.condicoes),
            casos=[c.identificador for c in casos], repeticoes=args.repeticoes, parametros=configuracao.para_dict(),
            hash_prompts={papel: prompts.hash(papel) for papel in ("gerador", "refinador", avaliador.PAPEL)}, agente=dict(agente),
        )
        experimento: Experimento = Experimento(executores, casos, args.repeticoes, RegistroJSONL(pasta / self.EXECUCOES))
        print(f"{experimento.total()} execuções; resultados em {pasta}", file=sys.stderr)
        metadados.gravar(pasta / self.METADADOS)
        try:
            experimento.executar(lambda linha: print(linha, file=sys.stderr))
        finally:
            metadados.fim = agora()
            metadados.gravar(pasta / self.METADADOS)
        return self._relatorio(pasta)

    def _relatorio(self, pasta: Path) -> int:
        """Gera o relatório da pasta a partir dos registros."""
        metadados: Metadados = Metadados.ler(pasta / self.METADADOS)
        if metadados.condicoes and metadados.condicoes[0].startswith("variacao:"):
            return self._relatorio_variacoes(pasta)
        execucoes: list[Execucao] = [Execucao.de_dict(dados) for dados in RegistroJSONL(pasta / self.EXECUCOES).ler()]
        casos: list[Caso] = RepositorioCasos(self.RAIZ / "casos" / "casos.json").carregar()
        cabecalho: list[str] = [
            f"- **Início / fim:** {metadados.inicio} / {metadados.fim or '—'}",
            f"- **Nível:** {metadados.nivel}; **condições:** {', '.join(metadados.condicoes)}; **repetições:** {metadados.repeticoes}",
            f"- **Casos:** {', '.join(metadados.casos)}",
            f"- **Modelo e parâmetros (iguais nas condições e nos papéis):** {metadados.parametros}",
            f"- **Prompts (sha256):** {metadados.hash_prompts}",
            f"- **Agente:** {metadados.agente}",
        ]
        referencia: VerificadorReferencia | None = self._referencia() if metadados.nivel == self.NIVEL else None
        texto: str = GeradorRelatorio("Resultados do experimento", cabecalho, casos, execucoes, referencia).gerar()
        (pasta / self.RELATORIO).write_text(texto, encoding="utf-8")
        print(f"Relatório: {pasta / self.RELATORIO}", file=sys.stderr)
        return 0

    def _repositorio(self) -> RepositorioCasos:
        """Casos de teste."""
        return RepositorioCasos(self.RAIZ / "casos" / "casos.json")

    def _referencia(self) -> VerificadorReferencia:
        """Verificador de referência com os proibidos gerais."""
        return VerificadorReferencia(self._repositorio().proibidos_gerais())

    def _variacoes(self, args: argparse.Namespace) -> int:
        """Roda uma variação controlada e gera o relatório da pasta."""
        pasta: Path = args.saida
        if (pasta / self.EXECUCOES).exists():
            raise ErroEntrada(f"{pasta / self.EXECUCOES} já existe. Use outra pasta para não misturar experimentos.")
        todas: list[RespostaInjetada] = RespostaInjetada.ler_todas(self.RAIZ / "casos" / "variacoes.json")
        padrao: dict[str, str | None] = {"avaliador": None, "refinamento": "problematica", "refinamento_cego": "problematica",
                                         "revisao_forcada": "adequada"}
        escolhidas: list[RespostaInjetada] = (
            [r for r in todas if r.identificador in args.respostas] if args.respostas
            else [r for r in todas if padrao[args.tipo] in (None, r.tipo)]
        )
        if not escolhidas:
            raise ErroEntrada("Nenhuma resposta injetada selecionada.")
        configuracao: ConfiguracaoModelo
        prompts: Prompts
        executores: dict[str, Executor]
        avaliador: AvaliadorBasico
        cego: bool = args.tipo == "refinamento_cego"
        configuracao, prompts, executores, avaliador = self._montar(args.env, "iterativo", args.max_avaliacoes, cego=cego)
        agente: Executor = executores["reflexao"]
        assert isinstance(agente, AgenteReflexao) and isinstance(avaliador, Avaliador)
        casos: dict[str, Caso] = {c.identificador: c for c in self._repositorio().carregar()}
        variacoes: Variacoes = Variacoes(agente.gerador, avaliador, agente, casos, self._referencia())
        metodo: dict[str, Any] = {"avaliador": variacoes.avaliador_repetido, "refinamento": variacoes.refinamento,
                                  "refinamento_cego": variacoes.refinamento, "revisao_forcada": variacoes.revisao_forcada}
        metadados: Metadados = Metadados(
            inicio=agora(), nivel=self.NIVEL, condicoes=[f"variacao:{args.tipo}"], casos=[r.identificador for r in escolhidas],
            repeticoes=args.repeticoes, parametros=configuracao.para_dict(),
            hash_prompts={papel: prompts.hash(papel) for papel in ("gerador", "refinador", avaliador.PAPEL)},
            agente={"tipo": "iterativo", "max_avaliacoes": args.max_avaliacoes, "pontuacao_minima": 9, "parada": self.PARADA,
                    "diagnostico": "omitido (refinamento cego)" if cego else "completo"},
        )
        registro: RegistroJSONL = RegistroJSONL(pasta / self.EXECUCOES)
        metadados.gravar(pasta / self.METADADOS)
        total: int = len(escolhidas) * args.repeticoes
        feitas: int = 0
        try:
            repeticao: int
            for repeticao in range(1, args.repeticoes + 1):
                injetada: RespostaInjetada
                for injetada in escolhidas:
                    dados: dict[str, Any] = metodo[args.tipo](injetada, repeticao)
                    registro.adicionar(dados)
                    feitas += 1
                    print(f"[{feitas}/{total}] {injetada.identificador} r{repeticao}", file=sys.stderr)
        finally:
            metadados.fim = agora()
            metadados.gravar(pasta / self.METADADOS)
        return self._relatorio_variacoes(pasta)

    def _relatorio_variacoes(self, pasta: Path) -> int:
        """Relatório de uma pasta de variações."""
        metadados: Metadados = Metadados.ler(pasta / self.METADADOS)
        cabecalho: list[str] = [
            f"- **Início / fim:** {metadados.inicio} / {metadados.fim or '—'}",
            f"- **Variação:** {', '.join(metadados.condicoes)}; **respostas:** {', '.join(metadados.casos)}; **repetições:** {metadados.repeticoes}",
            f"- **Modelo e parâmetros:** {metadados.parametros}",
            f"- **Prompts (sha256):** {metadados.hash_prompts}",
            f"- **Agente:** {metadados.agente}",
            "- **Respostas injetadas:** `casos/variacoes.json` (escritas antes das execuções)",
        ]
        texto: str = RelatorioVariacoes(RegistroJSONL(pasta / self.EXECUCOES).ler(), cabecalho).gerar()
        (pasta / self.RELATORIO).write_text(texto, encoding="utf-8")
        print(f"Relatório: {pasta / self.RELATORIO}", file=sys.stderr)
        return 0

    def _consistencia(self, args: argparse.Namespace) -> int:
        """Relatório de consistência do avaliador nas pastas indicadas."""
        execucoes: list[tuple[str, Execucao]] = [
            (pasta.name, Execucao.de_dict(dados)) for pasta in args.pastas for dados in RegistroJSONL(pasta / self.EXECUCOES).ler()
        ]
        if not execucoes:
            raise ErroEntrada("Nenhuma execução nas pastas indicadas.")
        args.saida.write_text(ConsistenciaAvaliador(execucoes).gerar([str(p) for p in args.pastas]), encoding="utf-8")
        print(f"Relatório: {args.saida}", file=sys.stderr)
        return 0

    def _revisao(self, args: argparse.Namespace) -> int:
        """Prepara o formulário cego ou compara a revisão preenchida."""
        execucoes: dict[str, Execucao] = {
            dados["identificador"]: Execucao.de_dict(dados) for dados in RegistroJSONL(args.resultados / self.EXECUCOES).ler()
        }
        casos: dict[str, Caso] = {c.identificador: c for c in self._repositorio().carregar()}
        revisao: RevisaoHumana = RevisaoHumana(args.pasta, casos, self._referencia())
        if args.acao == "preparar":
            if not args.execucoes:
                raise ErroEntrada("Informe as execuções a revisar (--execucoes ID ou ID:versão).")
            itens: list[ItemRevisao] = []
            especificacao: str
            for especificacao in args.execucoes:
                identificador: str
                _separador: str
                versao: str
                identificador, _separador, versao = especificacao.partition(":")
                if identificador not in execucoes:
                    raise ErroEntrada(f"Execução {identificador} não encontrada em {args.resultados}.")
                total: int = len(execucoes[identificador].iteracoes)
                numero: int = int(versao) if versao.isdigit() else total
                if not 1 <= numero <= total:
                    raise ErroEntrada(f"{identificador} tem {total} versão(ões); pedida a {versao}.")
                itens.append(ItemRevisao(execucoes[identificador], numero))
            revisao.preparar(itens)
            print(f"Formulário: {args.pasta / RevisaoHumana.FORMULARIO}; preencha {args.pasta / RevisaoHumana.RESPOSTAS}", file=sys.stderr)
            return 0
        revisao.comparar(execucoes)
        print(f"Comparação: {args.pasta / RevisaoHumana.COMPARACAO}", file=sys.stderr)
        return 0


def main(argv: list[str] | None = None) -> int:
    """Executa a aplicação."""
    return AplicacaoCLI().executar(argv)
