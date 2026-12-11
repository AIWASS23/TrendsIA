"""Linha de comando.

Exemplos (na pasta p3a-1-reflection/):
    python -m reflexao perguntar "Esqueci minha senha e minha conta foi bloqueada."
    python -m reflexao executar --condicoes simples reflexao --casos R01 R02 --saida resultados/meu_teste
    python -m reflexao relatorio resultados/basico
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import ClassVar

from reflexao.agente import AgenteReflexao, AgenteReflexaoBasico, ControleParada, GeracaoSimples, Gerador
from reflexao.ambiente import Ambiente
from reflexao.avaliador import Avaliador, AvaliadorBasico
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroEntrada, ErroReflexao
from reflexao.experimento import ErroExperimento, Executor, Experimento, Metadados, RegistroJSONL
from reflexao.llm import ClienteGemini
from reflexao.modelos import Caso, Execucao, RepositorioCasos
from reflexao.prompts import Prompts
from reflexao.relatorio import GeradorRelatorio
from reflexao.relogio import agora


class AplicacaoCLI:
    """Interpreta os argumentos e executa os comandos."""

    RAIZ: ClassVar[Path] = Path(__file__).resolve().parent.parent
    NIVEL: ClassVar[str] = "intermediario"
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

        relatorio: argparse.ArgumentParser = sub.add_parser("relatorio", help="refaz o relatório de uma pasta de resultados")
        relatorio.add_argument("pasta", type=Path)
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

    def _montar(self, env: Path, agente: str, max_avaliacoes: int) -> tuple[ConfiguracaoModelo, Prompts, dict[str, Executor], AvaliadorBasico]:
        """Configuração, prompts e as duas condições, com o mesmo modelo, os mesmos parâmetros e o mesmo avaliador."""
        configuracao: ConfiguracaoModelo = ConfiguracaoModelo.ler(self.RAIZ / "configs" / "modelo.json")
        prompts: Prompts = Prompts(self.RAIZ / "prompts")
        cliente: ClienteGemini = ClienteGemini(Ambiente.carregar(env), configuracao)
        gerador: Gerador = Gerador(cliente, prompts)
        avaliador: AvaliadorBasico = AvaliadorBasico(cliente, prompts) if agente == "basico" else Avaliador(cliente, prompts)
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
        configuracao, prompts, todos, avaliador = self._montar(args.env, args.agente, args.max_avaliacoes)
        executores: dict[str, Executor] = {nome: todos[nome] for nome in args.condicoes}
        agente: dict[str, object] = (
            {"tipo": "basico", "revisoes": 1, "parada": "fixa: uma revisão (nível Básico)"} if args.agente == "basico" else
            {"tipo": "iterativo", "max_avaliacoes": args.max_avaliacoes, "pontuacao_minima": 9,
             "parada": "fora do escopo → encaminhar; relato insuficiente → solicitar informações; aprovável → aprovar; "
                       "limite → interromper; sem progresso → interromper; senão → revisar"}
        )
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
        texto: str = GeradorRelatorio("Resultados do experimento", cabecalho, casos, execucoes).gerar()
        (pasta / self.RELATORIO).write_text(texto, encoding="utf-8")
        print(f"Relatório: {pasta / self.RELATORIO}", file=sys.stderr)
        return 0


def main(argv: list[str] | None = None) -> int:
    """Executa a aplicação."""
    return AplicacaoCLI().executar(argv)
