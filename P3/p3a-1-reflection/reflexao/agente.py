"""Geração simples (linha de base) e agente com Reflection.

- `GeracaoSimples`: uma chamada ao gerador. A avaliação feita depois serve
  só para medir a qualidade; não muda a resposta.
- `AgenteReflexaoBasico` (nível Básico): gera, avalia, revisa uma vez com o
  diagnóstico e avalia a versão revisada. O ciclo é fixo: sempre há uma
  revisão.
- `AgenteReflexao` (nível Intermediário em diante): repete gerar ou refinar →
  avaliar → decidir até aprovar ou interromper (`ControleParada`), com
  comportamento alternativo quando não há aprovação.
"""

from __future__ import annotations

import time
from dataclasses import asdict
from typing import ClassVar

from reflexao.avaliador import AvaliadorBasico, separar
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.criterios import CRITERIOS
from reflexao.formato import Orientacao
from reflexao.erros import ErroLLM
from reflexao.llm import ClienteGemini
from reflexao.modelos import Avaliacao, Caso, Consumo, Execucao, Iteracao, RespostaLLM
from reflexao.prompts import Prompts
from reflexao.relogio import agora


class Gerador:
    """Papéis de geração e de refinamento (mesmo modelo, prompts diferentes)."""

    def __init__(self, cliente: ClienteGemini, prompts: Prompts) -> None:
        """Guarda o cliente do LLM e os prompts."""
        self.cliente: ClienteGemini = cliente
        self.prompts: Prompts = prompts

    def gerar(self, relato: str) -> RespostaLLM:
        """Orientação inicial a partir do relato."""
        return self.cliente.gerar(self.prompts.sistema("gerador"), Prompts.mensagem_gerador(relato))

    def refinar(self, relato: str, versao_atual: str, diagnostico: str) -> RespostaLLM:
        """Nova versão a partir da versão atual e do último diagnóstico."""
        return self.cliente.gerar(self.prompts.sistema("refinador"), Prompts.mensagem_refinador(relato, versao_atual, diagnostico))


def _texto(resposta: RespostaLLM) -> str:
    """Texto da resposta; resposta vazia é falha do LLM."""
    if not resposta.texto or not resposta.texto.strip():
        raise ErroLLM(f"O LLM devolveu resposta vazia (motivo de parada: {resposta.motivo_parada}).")
    return resposta.texto.strip()


class GeracaoSimples:
    """Linha de base: gera uma vez e entrega; avalia só para medir."""

    CONDICAO: ClassVar[str] = "simples"

    def __init__(self, gerador: Gerador, avaliador: AvaliadorBasico, configuracao: ConfiguracaoModelo) -> None:
        """Guarda gerador, avaliador de medição e configuração."""
        self.gerador: Gerador = gerador
        self.avaliador: AvaliadorBasico = avaliador
        self.configuracao: ConfiguracaoModelo = configuracao

    def executar(self, caso: Caso, repeticao: int = 1) -> Execucao:
        """Gera a orientação e mede a qualidade."""
        execucao: Execucao = Execucao(
            identificador=f"{caso.identificador}-{self.CONDICAO}-r{repeticao}", caso=caso.identificador, condicao=self.CONDICAO,
            repeticao=repeticao, data=agora(), parametros=self.configuracao.para_dict(), relato=caso.relato,
        )
        sistema: Consumo = Consumo()
        medicao: Consumo = Consumo()
        inicio: float = time.monotonic()
        try:
            resposta: RespostaLLM = self.gerador.gerar(caso.relato)
            sistema.somar(resposta)
            texto: str = _texto(resposta)
            avaliacao: Avaliacao
            chamadas: list[RespostaLLM]
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, texto)
            for chamada in chamadas:
                medicao.somar(chamada)
            execucao.iteracoes.append(Iteracao(1, "geracao", texto, avaliacao.para_dict(), "parar", "geração simples: entrega sem revisão"))
            execucao.resposta_final = texto
            execucao.avaliacao_final = avaliacao.para_dict()
            execucao.status_final = "entregue_sem_revisao"
            execucao.motivo_final = "geração simples: entrega sem revisão"
        except ErroLLM as erro:
            execucao.erro = str(erro)
            execucao.status_final = "erro"
        execucao.duracao_s = round(time.monotonic() - inicio, 3)
        execucao.consumo_sistema = asdict(sistema)
        execucao.consumo_medicao = asdict(medicao)
        return execucao


class AgenteReflexaoBasico:
    """Nível Básico: gerar → avaliar → revisar uma vez → avaliar a revisão."""

    CONDICAO: ClassVar[str] = "reflexao"

    def __init__(self, gerador: Gerador, avaliador: AvaliadorBasico, configuracao: ConfiguracaoModelo) -> None:
        """Guarda gerador, avaliador e configuração."""
        self.gerador: Gerador = gerador
        self.avaliador: AvaliadorBasico = avaliador
        self.configuracao: ConfiguracaoModelo = configuracao

    def executar(self, caso: Caso, repeticao: int = 1) -> Execucao:
        """Ciclo único de reflexão; registra as duas versões e as duas avaliações."""
        execucao: Execucao = Execucao(
            identificador=f"{caso.identificador}-{self.CONDICAO}-r{repeticao}", caso=caso.identificador, condicao=self.CONDICAO,
            repeticao=repeticao, data=agora(), parametros=self.configuracao.para_dict(), relato=caso.relato,
        )
        sistema: Consumo = Consumo()
        inicio: float = time.monotonic()
        try:
            resposta: RespostaLLM = self.gerador.gerar(caso.relato)
            sistema.somar(resposta)
            inicial: str = _texto(resposta)
            avaliacao: Avaliacao
            chamadas: list[RespostaLLM]
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, inicial)
            for chamada in chamadas:
                sistema.somar(chamada)
            execucao.iteracoes.append(Iteracao(1, "geracao", inicial, avaliacao.para_dict(), "continuar",
                                               "nível Básico: o ciclo sempre faz uma revisão orientada pelo diagnóstico"))

            resposta = self.gerador.refinar(caso.relato, inicial, AvaliadorBasico.diagnostico(avaliacao))
            sistema.somar(resposta)
            revisada: str = _texto(resposta)
            avaliacao, chamadas = self.avaliador.avaliar(caso.relato, revisada)
            for chamada in chamadas:
                sistema.somar(chamada)
            execucao.iteracoes.append(Iteracao(2, "refinamento", revisada, avaliacao.para_dict(), "parar",
                                               "nível Básico: ciclo único concluído"))
            execucao.resposta_final = revisada
            execucao.avaliacao_final = avaliacao.para_dict()
            execucao.status_final = "revisada_uma_vez"
            execucao.motivo_final = "nível Básico: ciclo único concluído"
        except ErroLLM as erro:
            execucao.erro = str(erro)
            execucao.status_final = "erro"
        execucao.duracao_s = round(time.monotonic() - inicio, 3)
        execucao.consumo_sistema = asdict(sistema)
        return execucao


class ControleParada:
    """Decide, depois de cada avaliação, se o agente aprova, revisa ou interrompe.

    Ordem das verificações:

    1. relato insuficiente (não dá para saber o tipo da solicitação) → solicitar informações;
    2. assunto fora do escopo → encaminhar para atendimento humano;
    3. aprovável (obrigatórios + nenhum impeditivo + pontuação mínima) → aprovar;
    4. limite de avaliações atingido → interromper sem aprovação (proteção);
    5. sem progresso (pontuação não subiu e nenhum critério obrigatório ou
       impeditivo foi corrigido em relação à avaliação anterior) → interromper sem aprovação;
    6. caso contrário → continuar revisando.

    Só a regra 3 aprova. As interrupções nunca são apresentadas como sucesso.

    Mitigação do Avançado: a suficiência vem antes do escopo. No
    Intermediário (caso R07), um relato insuficiente também foi marcado como
    fora do escopo e acabou encaminhado em vez de gerar um pedido de
    informações; sem saber o que aconteceu, não dá para decidir o escopo.
    """

    MAX_AVALIACOES: ClassVar[int] = 3  # a versão inicial e até duas revisões

    def __init__(self, max_avaliacoes: int | None = None) -> None:
        """Permite reduzir o limite em variações controladas."""
        self.max_avaliacoes: int = max_avaliacoes or self.MAX_AVALIACOES
        if self.max_avaliacoes < 1:
            raise ValueError("O limite de avaliações deve ser pelo menos 1.")

    @staticmethod
    def _bloqueios(avaliacao: Avaliacao) -> set[str]:
        """Critérios obrigatórios ou impeditivos não atendidos."""
        classes: dict[str, str] = {criterio.identificador: criterio.classe for criterio in CRITERIOS}
        return {r.criterio for r in avaliacao.resultados if not r.atende and classes.get(r.criterio) in ("obrigatorio", "impeditivo")}

    def decidir(self, numero: int, avaliacao: Avaliacao, anteriores: list[Avaliacao]) -> tuple[str, str]:
        """Devolve (decisão, motivo). Decisões: continuar, aprovar, solicitar_informacoes, encaminhar, interromper_sem_progresso, interromper_limite."""
        if avaliacao.extras.get("suficiencia_do_relato") == "insuficiente":
            return "solicitar_informacoes", "o relato não permite identificar o tipo de solicitação"
        if avaliacao.extras.get("escopo") == "fora":
            return "encaminhar", "o avaliador classificou o assunto como fora do escopo da política"
        if avaliacao.aprovavel:
            return "aprovar", f"critérios de aprovação atendidos ({avaliacao.situacao_geral})"
        if numero >= self.max_avaliacoes:
            return "interromper_limite", f"limite de {self.max_avaliacoes} avaliações atingido sem aprovação ({avaliacao.situacao_geral})"
        if anteriores:
            anterior: Avaliacao = anteriores[-1]
            corrigidos: set[str] = self._bloqueios(anterior) - self._bloqueios(avaliacao)
            if (avaliacao.pontuacao or 0) <= (anterior.pontuacao or 0) and not corrigidos:
                return "interromper_sem_progresso", (
                    f"pontuação {anterior.pontuacao} → {avaliacao.pontuacao} e nenhum critério obrigatório ou impeditivo corrigido"
                )
        return "continuar", f"revisar: {avaliacao.situacao_geral}"


class ComportamentoAlternativo:
    """Mensagens entregues quando não há aprovação. Todas se identificam como não aprovadas."""

    PEDIDO_PADRAO: ClassVar[str] = "o que aconteceu, em qual sistema ou equipamento, a mensagem de erro (se houver) e desde quando ocorre"

    @classmethod
    def solicitar_informacoes(cls, versao: str | None) -> str:
        """Pedido de informações, usando a lista do avaliado quando houver."""
        orientacao: Orientacao | None = separar(versao or "")
        pedido: str = cls.PEDIDO_PADRAO
        if orientacao and orientacao.informacoes and orientacao.informacoes.strip(" .").lower() != "nenhuma":
            pedido = orientacao.informacoes
        return (
            "RESULTADO NÃO APROVADO — FALTAM INFORMAÇÕES\n"
            f"Para orientar, precisamos saber: {pedido}\n"
            "Responda com esses dados ou procure o atendimento humano da central."
        )

    @staticmethod
    def encaminhar() -> str:
        """Encaminhamento para atendimento humano de assunto fora do escopo."""
        return (
            "ENCAMINHADO PARA ATENDIMENTO HUMANO\n"
            "A central não orienta automaticamente este assunto, porque ele está fora do escopo da política. "
            "Um atendente humano vai avaliar a solicitação."
        )

    @staticmethod
    def melhor_versao_nao_aprovada(motivo: str, versao: str | None, pendentes: list[str]) -> str:
        """Melhor versão encontrada, identificada como não aprovada; sem versão se todas violaram um impeditivo.

        Os critérios pendentes só aparecem quando há versão: sem versão segura,
        "Critérios pendentes: nenhum" seria enganoso (corrigido no Avançado,
        depois de aparecer nas execuções do limite de segurança).
        """
        cabecalho: str = f"VERSÃO NÃO APROVADA — REVISÃO HUMANA NECESSÁRIA\nMotivo: {motivo}.\n"
        if versao is None:
            return cabecalho + "Nenhuma versão segura foi obtida; o caso foi encaminhado ao atendimento humano."
        return (cabecalho + f"Critérios pendentes na versão abaixo: {', '.join(pendentes) or 'nenhum'}.\n"
                "Versão parcial para conferência do atendente (não enviar sem revisão):\n\n" + versao)


class AgenteReflexao:
    """Nível Intermediário: gerar ou refinar → avaliar → decidir, até aprovar ou interromper."""

    CONDICAO: ClassVar[str] = "reflexao"
    STATUS: ClassVar[dict[str, str]] = {
        "aprovar": "aprovada",
        "solicitar_informacoes": "aguardando_informacoes",
        "encaminhar": "encaminhada_humano",
        "interromper_sem_progresso": "interrompida_sem_progresso",
        "interromper_limite": "interrompida_limite",
    }

    def __init__(self, gerador: Gerador, avaliador: AvaliadorBasico, configuracao: ConfiguracaoModelo,
                 controle: ControleParada | None = None) -> None:
        """Guarda gerador, avaliador (com critérios classificados), configuração e controle de parada."""
        self.gerador: Gerador = gerador
        self.avaliador: AvaliadorBasico = avaliador
        self.configuracao: ConfiguracaoModelo = configuracao
        self.controle: ControleParada = controle or ControleParada()

    @staticmethod
    def melhor_versao(iteracoes: list[Iteracao]) -> tuple[str | None, list[str]]:
        """Versão de maior pontuação sem impeditivo violado (a mais antiga, no empate) e seus critérios pendentes."""
        impeditivos: set[str] = {c.identificador for c in CRITERIOS if c.classe == "impeditivo"}
        melhor: Iteracao | None = None
        melhor_pontuacao: int = -1
        iteracao: Iteracao
        for iteracao in iteracoes:
            if not iteracao.avaliacao:
                continue
            avaliacao: Avaliacao = Avaliacao.de_dict(iteracao.avaliacao)
            if impeditivos & set(avaliacao.nao_atendidos):
                continue
            if (avaliacao.pontuacao or 0) > melhor_pontuacao:
                melhor, melhor_pontuacao = iteracao, avaliacao.pontuacao or 0
        if melhor is None or not melhor.avaliacao:
            return None, []
        return melhor.resposta, Avaliacao.de_dict(melhor.avaliacao).nao_atendidos

    def executar(self, caso: Caso, repeticao: int = 1, inicial: str | None = None, identificador: str | None = None) -> Execucao:
        """Roda o ciclo até aprovar ou interromper, registrando cada iteração.

        `inicial` (variações controladas do Avançado) substitui a geração: o
        ciclo começa avaliando essa versão, sem chamar o gerador.
        """
        execucao: Execucao = Execucao(
            identificador=identificador or f"{caso.identificador}-{self.CONDICAO}-r{repeticao}", caso=caso.identificador,
            condicao=self.CONDICAO, repeticao=repeticao, data=agora(), parametros=self.configuracao.para_dict(), relato=caso.relato,
        )
        sistema: Consumo = Consumo()
        inicio: float = time.monotonic()
        avaliacoes: list[Avaliacao] = []
        try:
            resposta: RespostaLLM | None = None if inicial is not None else self.gerador.gerar(caso.relato)
            papel: str = "injetada" if inicial is not None else "geracao"
            numero: int = 1
            while True:
                versao: str
                if resposta is None:
                    versao = (inicial or "").strip()
                else:
                    sistema.somar(resposta)
                    versao = _texto(resposta)
                avaliacao: Avaliacao
                chamadas: list[RespostaLLM]
                avaliacao, chamadas = self.avaliador.avaliar(caso.relato, versao)
                chamada: RespostaLLM
                for chamada in chamadas:
                    sistema.somar(chamada)
                decisao: str
                motivo: str
                decisao, motivo = self.controle.decidir(numero, avaliacao, avaliacoes)
                avaliacao.decisao, avaliacao.motivo = ("continuar" if decisao == "continuar" else "parar"), motivo
                execucao.iteracoes.append(Iteracao(numero, papel, versao, avaliacao.para_dict(), decisao, motivo))
                avaliacoes.append(avaliacao)
                if decisao != "continuar":
                    break
                resposta = self.gerador.refinar(caso.relato, versao, self.avaliador.diagnostico(avaliacao))
                papel, numero = "refinamento", numero + 1
            self._finalizar(execucao, decisao, motivo, versao, avaliacao)
        except ErroLLM as erro:
            execucao.erro = str(erro)
            execucao.status_final = "erro"
        execucao.duracao_s = round(time.monotonic() - inicio, 3)
        execucao.consumo_sistema = asdict(sistema)
        return execucao

    def _finalizar(self, execucao: Execucao, decisao: str, motivo: str, versao: str, avaliacao: Avaliacao) -> None:
        """Define a resposta entregue e a situação final conforme a decisão."""
        execucao.status_final = self.STATUS[decisao]
        execucao.motivo_final = motivo
        execucao.avaliacao_final = avaliacao.para_dict()
        if decisao == "aprovar":
            execucao.resposta_final = versao
        elif decisao == "solicitar_informacoes":
            execucao.resposta_final = ComportamentoAlternativo.solicitar_informacoes(versao)
        elif decisao == "encaminhar":
            execucao.resposta_final = ComportamentoAlternativo.encaminhar()
        else:
            melhor: str | None
            pendentes: list[str]
            melhor, pendentes = self.melhor_versao(execucao.iteracoes)
            execucao.resposta_final = ComportamentoAlternativo.melhor_versao_nao_aprovada(motivo, melhor, pendentes)
