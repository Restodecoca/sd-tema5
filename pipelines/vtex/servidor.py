"""Servidor do pipeline: agenda ciclos de coleta e responde consultas por TCP (JSON por linha).

Protocolo (uma mensagem JSON por linha, resposta em uma linha):

    {"op": "status"}
    {"op": "consultar", "termo": "dipirona", "limite": 10}
    {"op": "historico", "sku": "00007536"}
    {"op": "coletar"}                      # dispara um ciclo agora (assincrono)
"""

from __future__ import annotations

import json
import logging
import socketserver
import threading
from collections.abc import Callable
from typing import Any, cast

from pipelines.vtex.modelos import ResumoCiclo
from pipelines.vtex.repositorio import Repositorio

logger = logging.getLogger(__name__)

LIMITE_LINHA = 64 * 1024
LIMITE_MAXIMO_CONSULTA = 200

Ciclo = Callable[[], ResumoCiclo]


class Agendador:
    """Executa ``ciclo`` periodicamente em uma thread; ciclos nunca se sobrepoem."""

    def __init__(self, ciclo: Ciclo, intervalo_s: float) -> None:
        self._ciclo = ciclo
        self._intervalo_s = intervalo_s
        self._parar = threading.Event()
        self._acordar = threading.Event()
        self._rodando = threading.Lock()
        self._thread = threading.Thread(target=self._laco, name="agendador", daemon=True)
        self.ultimo_resumo: ResumoCiclo | None = None

    def iniciar(self) -> None:
        """Comeca o laco (o primeiro ciclo roda imediatamente)."""
        self._thread.start()

    def parar(self) -> None:
        """Pede parada e espera a thread terminar o ciclo corrente."""
        self._parar.set()
        self._acordar.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5.0)

    def disparar(self) -> bool:
        """Antecipa o proximo ciclo. Devolve ``False`` se ja ha um em andamento."""
        if self._rodando.locked():
            return False
        self._acordar.set()
        return True

    @property
    def em_andamento(self) -> bool:
        """Indica se um ciclo esta rodando agora."""
        return self._rodando.locked()

    def _laco(self) -> None:
        while not self._parar.is_set():
            with self._rodando:
                try:
                    self.ultimo_resumo = self._ciclo()
                except Exception:
                    logger.exception("ciclo falhou")
            self._acordar.wait(self._intervalo_s)
            self._acordar.clear()


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        servidor = cast("ServidorPipeline", self.server)
        while True:
            linha = self.rfile.readline(LIMITE_LINHA + 1)
            if not linha:
                return
            if len(linha) > LIMITE_LINHA:
                self._enviar({"status": "erro", "erro": "mensagem grande demais"})
                return
            self._enviar(servidor.processar(linha))

    def _enviar(self, resposta: dict[str, Any]) -> None:
        try:
            self.wfile.write(json.dumps(resposta, ensure_ascii=False).encode() + b"\n")
        except OSError:
            return


class ServidorPipeline(socketserver.ThreadingTCPServer):
    """Servidor TCP multithread sobre o banco do pipeline."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self, endereco: tuple[str, int], banco: Repositorio, agendador: Agendador | None = None
    ) -> None:
        super().__init__(endereco, _Handler)
        self._banco = banco
        self._agendador = agendador

    def processar(self, linha: bytes) -> dict[str, Any]:
        """Valida e executa uma requisicao; nunca levanta para o handler."""
        try:
            pedido = json.loads(linha)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"status": "erro", "erro": "JSON invalido"}
        if not isinstance(pedido, dict):
            return {"status": "erro", "erro": "a requisicao deve ser um objeto JSON"}
        dados = cast("dict[str, Any]", pedido)
        operacao = dados.get("op")
        try:
            if operacao == "status":
                return self._status()
            if operacao == "consultar":
                termo = dados.get("termo")
                if not isinstance(termo, str) or not termo.strip():
                    return {"status": "erro", "erro": "informe 'termo'"}
                limite = dados.get("limite", 20)
                if not isinstance(limite, int) or isinstance(limite, bool) or limite < 1:
                    return {"status": "erro", "erro": "'limite' invalido"}
                itens = self._banco.buscar(termo, min(limite, LIMITE_MAXIMO_CONSULTA))
                return {"status": "ok", "op": "consultar", "resultados": itens}
            if operacao == "historico":
                sku = dados.get("sku")
                if not isinstance(sku, str) or not sku:
                    return {"status": "erro", "erro": "informe 'sku'"}
                return {"status": "ok", "op": "historico", "precos": self._banco.historico(sku)}
            if operacao == "coletar":
                if self._agendador is None:
                    return {"status": "erro", "erro": "servidor sem agendador"}
                return {"status": "ok", "op": "coletar", "iniciado": self._agendador.disparar()}
        except Exception:
            logger.exception("erro ao processar %r", operacao)
            return {"status": "erro", "erro": "erro interno"}
        return {"status": "erro", "erro": f"operacao desconhecida: {operacao!r}"}

    def _status(self) -> dict[str, Any]:
        resposta: dict[str, Any] = {"status": "ok", "op": "status", **self._banco.contagens()}
        if self._agendador is not None:
            resposta["ciclo_em_andamento"] = self._agendador.em_andamento
        return resposta
