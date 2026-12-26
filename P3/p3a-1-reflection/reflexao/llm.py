"""Integração com o Gemini pela API oficial (SDK `google-genai`).

Único módulo que conhece a API. Traduz erros em exceções da aplicação e mede
latência, tokens e novas tentativas feitas pelo SDK.
"""

from __future__ import annotations

import logging
import time
from typing import ClassVar

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from reflexao.ambiente import Ambiente
from reflexao.configuracao import ConfiguracaoModelo
from reflexao.erros import ErroConfiguracao, ErroLLM
from reflexao.modelos import RespostaLLM


class ContadorTentativas(logging.Handler):
    """Conta as novas tentativas que o SDK registra no log ("Retrying ...")."""

    def __init__(self) -> None:
        """Começa a contagem em zero."""
        super().__init__(logging.INFO)
        self.total: int = 0

    def emit(self, record: logging.LogRecord) -> None:
        """Soma uma tentativa para cada mensagem de nova tentativa do SDK."""
        if record.getMessage().startswith("Retrying"):
            self.total += 1


class ClienteGemini:
    """Faz chamadas ao Gemini com os parâmetros da configuração."""

    # Plano gratuito: 15 requisições por minuto (HTTP 429 com "retry in ~20 s").
    # Espera inicial de 5 s, dobrando a cada tentativa (5, 10, 20, 40 s): cobre a janela de 1 minuto.
    TENTATIVAS: ClassVar[int] = 5
    ESPERA_INICIAL_S: ClassVar[float] = 5.0
    LOGGER_SDK: ClassVar[str] = "google_genai._api_client"

    def __init__(self, ambiente: Ambiente, configuracao: ConfiguracaoModelo, cliente: genai.Client | None = None) -> None:
        """Cria o cliente da API; `cliente` pode ser injetado nos testes."""
        self.ambiente: Ambiente = ambiente
        self.configuracao: ConfiguracaoModelo = configuracao
        self.cliente: genai.Client = cliente or self._criar_cliente()
        self._ultima_chamada: float | None = None

    def _respeitar_intervalo(self) -> None:
        """Garante `pausa_s` entre o fim de uma chamada e o início da próxima (limite de requisições por minuto)."""
        if self._ultima_chamada is not None:
            restante: float = self.ambiente.pausa_s - (time.monotonic() - self._ultima_chamada)
            if restante > 0:
                time.sleep(restante)

    def _criar_cliente(self) -> genai.Client:
        """Cliente com timeout por tentativa e novas tentativas limitadas em falhas temporárias."""
        opcoes: types.HttpOptions = types.HttpOptions(
            timeout=max(1, round(self.ambiente.timeout_s * 1000)),  # o SDK espera milissegundos
            retry_options=types.HttpRetryOptions(attempts=self.TENTATIVAS, initial_delay=self.ESPERA_INICIAL_S, max_delay=60.0),
        )
        return genai.Client(api_key=self.ambiente.api_key, http_options=opcoes)

    def parametros(self, sistema: str, esquema: type[BaseModel] | None) -> types.GenerateContentConfig:
        """Parâmetros da chamada; com `esquema`, a resposta é um JSON imposto pela API."""
        c: ConfiguracaoModelo = self.configuracao
        return types.GenerateContentConfig(
            system_instruction=sistema,
            temperature=c.temperatura,
            top_p=c.top_p,
            max_output_tokens=c.max_tokens,
            thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel(c.pensamento.upper())),
            response_mime_type="application/json" if esquema else None,
            response_json_schema=esquema.model_json_schema() if esquema else None,
        )

    def gerar(self, sistema: str, usuario: str, esquema: type[BaseModel] | None = None) -> RespostaLLM:
        """Uma chamada. Chave ou modelo inválidos: `ErroConfiguracao`; falhas de comunicação: `ErroLLM`."""
        contador: ContadorTentativas = ContadorTentativas()
        logger_sdk: logging.Logger = logging.getLogger(self.LOGGER_SDK)
        nivel_anterior: int = logger_sdk.level
        logger_sdk.setLevel(logging.INFO)
        logger_sdk.addHandler(contador)
        self._respeitar_intervalo()
        inicio: float = time.monotonic()  # a espera do intervalo não entra na latência
        try:
            resposta: types.GenerateContentResponse = self.cliente.models.generate_content(
                model=self.configuracao.modelo, contents=usuario, config=self.parametros(sistema, esquema)
            )
        except errors.ClientError as erro:
            raise self._traduzir_erro_cliente(erro) from None
        except errors.ServerError as erro:
            raise ErroLLM(f"LLM indisponível (HTTP {erro.code}) após {self.TENTATIVAS} tentativas.") from None
        except errors.APIError as erro:
            raise ErroLLM(f"Erro da API (HTTP {erro.code}): {erro.message}") from None
        except httpx.TimeoutException:
            raise ErroLLM(f"Timeout: sem resposta em {self.ambiente.timeout_s:g} s por tentativa, em {self.TENTATIVAS} tentativas.") from None
        except httpx.TransportError:
            raise ErroLLM("Sem conexão com a API do Gemini.") from None
        finally:
            logger_sdk.removeHandler(contador)
            logger_sdk.setLevel(nivel_anterior)
            self._ultima_chamada = time.monotonic()
        latencia: float = time.monotonic() - inicio
        uso: types.GenerateContentResponseUsageMetadata | None = resposta.usage_metadata
        motivo: str | None = None
        if resposta.candidates and resposta.candidates[0].finish_reason is not None:
            motivo = resposta.candidates[0].finish_reason.name
        return RespostaLLM(
            texto=resposta.text, latencia_s=latencia,
            tokens_entrada=uso.prompt_token_count if uso else None, tokens_saida=uso.candidates_token_count if uso else None,
            motivo_parada=motivo, modelo=resposta.model_version, tentativas_extras=contador.total,
        )

    def _traduzir_erro_cliente(self, erro: errors.ClientError) -> Exception:
        """Erros 4xx: chave e modelo são configuração; cota e o resto são falha do LLM."""
        detalhe: str = (erro.message or "").replace(self.ambiente.api_key, "***")
        if erro.code in (401, 403) or "API key" in detalhe:
            return ErroConfiguracao(f"Chave de API recusada (HTTP {erro.code}). Confira GEMINI_API_KEY.")
        if erro.code == 404:
            return ErroConfiguracao(f"Modelo não encontrado: {self.configuracao.modelo!r}.")
        if erro.code == 429:
            return ErroLLM(f"Limite de requisições ou cota esgotada (HTTP 429) após {self.TENTATIVAS} tentativas.")
        return ErroLLM(f"A API recusou a requisição (HTTP {erro.code}): {detalhe}")
