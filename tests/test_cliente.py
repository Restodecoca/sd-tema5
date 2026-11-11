import socketserver
import threading
import time
from typing import cast

import pytest

from sd_tema5.cliente import (
    ClienteAgregador,
    formatar_comparacao,
    formatar_consulta,
    formatar_moeda,
    formatar_stats,
)
from sd_tema5.dados import CESTA_DEMO
from sd_tema5.mensagens import (
    Falha,
    ItemFonte,
    MelhorItem,
    RankingFonte,
    RespostaConsulta,
    RespostaStats,
    ResultadoConsolidado,
    ResultadoFonte,
    Tempos,
)
from sd_tema5.protocolo import codificar
from tests.apoio import Infra


def test_formatar_moeda() -> None:
    assert formatar_moeda(5) == "R$ 0,05"
    assert formatar_moeda(499) == "R$ 4,99"
    assert formatar_moeda(2490) == "R$ 24,90"
    assert formatar_moeda(123456) == "R$ 1.234,56"


def resultado(fonte: str, preco: int, nome: str = "Dipirona 500mg") -> ResultadoConsolidado:
    return ResultadoConsolidado(
        fonte=fonte,
        consulta="dipirona",
        nome=nome,
        categoria="medicamentos",
        preco_centavos=preco,
        estoque=10,
    )


def resposta_exemplo(*, com_falha: bool = False) -> RespostaConsulta:
    resultados = [
        resultado("Drogaria Popular", 469),
        resultado("Farmácia Saúde", 529),
    ]
    falhas = (
        [Falha(fonte="Farmácia Central", tipo="timeout", erro="tempo esgotado")]
        if com_falha
        else []
    )
    return RespostaConsulta(
        op="consultar",
        modo="concorrente",
        produtos=["dipirona"],
        resultados=resultados,
        melhor=resultados[0],
        por_fonte=[
            ResultadoFonte(
                fonte="Drogaria Popular",
                ok=True,
                tempo_ms=20.0,
                itens=[ItemFonte(consulta="dipirona", nome="Dipirona 500mg", preco_centavos=469)],
            )
        ],
        falhas=falhas,
        tempos=Tempos(
            total_ms=82.3,
            por_fonte={"Drogaria Popular": 20.0, "Farmácia Saúde": 21.0},
            sequencial_equivalente_ms=318.7,
        ),
    )


def test_formatar_consulta_destaca_menor_preco_e_tempos() -> None:
    texto = formatar_consulta(resposta_exemplo())
    assert "Consulta de 'dipirona' (modo: concorrente)" in texto
    assert "Drogaria Popular" in texto
    assert "R$ 4,69" in texto
    assert "R$ 5,29" in texto
    assert "Menor preço: R$ 4,69 - Drogaria Popular" in texto
    assert "Tempo total: 82.3 ms" in texto
    assert "Soma sequencial: 318.7 ms" in texto
    assert "Ganho: 3.9x" in texto
    assert "Falhas: nenhuma" in texto


def test_formatar_consulta_mostra_falhas() -> None:
    texto = formatar_consulta(resposta_exemplo(com_falha=True))
    assert "Falhas: Farmácia Central (timeout)" in texto


def resposta_comparacao() -> RespostaConsulta:
    resultados = [
        resultado("Drogaria Popular", 469),
        resultado("Farmácia Saúde", 529),
        resultado("Drogaria Popular", 700, "Soro Fisiológico 0,9% 500ml"),
    ]
    return RespostaConsulta(
        op="comparar",
        modo="concorrente",
        produtos=["dipirona", "soro"],
        resultados=resultados,
        melhor=resultados[0],
        por_fonte=[],
        falhas=[],
        tempos=Tempos(total_ms=90.0, por_fonte={}, sequencial_equivalente_ms=350.0),
        ranking=[
            RankingFonte(
                fonte="Drogaria Popular",
                total_centavos=1169,
                completo=True,
                itens_faltantes=[],
            ),
            RankingFonte(
                fonte="Farmácia Saúde",
                total_centavos=1200,
                completo=False,
                itens_faltantes=["soro"],
            ),
        ],
        melhor_por_item=[
            MelhorItem(
                consulta="dipirona",
                fonte="Drogaria Popular",
                nome="Dipirona 500mg",
                preco_centavos=469,
            ),
            MelhorItem(
                consulta="soro",
                fonte="Drogaria Popular",
                nome="Soro Fisiológico 0,9% 500ml",
                preco_centavos=700,
            ),
        ],
    )


def test_formatar_comparacao_mostra_ranking() -> None:
    texto = formatar_comparacao(resposta_comparacao())
    assert "Ranking por custo total" in texto
    assert "Drogaria Popular" in texto
    assert "R$ 11,69" in texto
    assert "completo" in texto
    assert "incompleto" in texto
    assert "Melhor opção por item" in texto
    assert "soro" in texto


def test_formatar_stats() -> None:
    stats = RespostaStats(
        uptime_s=12.3,
        consultas=2,
        comparacoes=1,
        falhas=0,
        modo_sequencial=1,
        modo_concorrente=1,
        pool_criacoes=4,
        pool_reusos=8,
        usar_pool=True,
        max_workers=16,
        fontes=["A", "B", "C", "D"],
    )
    texto = formatar_stats(stats)
    assert "12.3 s" in texto
    assert "Consultas: 2" in texto
    assert "1 comparações" in texto
    assert "pool: 4 criadas, 8 reutilizadas" in texto


def test_cliente_consulta_agregador_real(infra: Infra) -> None:
    with ClienteAgregador(*infra.agregador.endereco, timeout_s=5.0) as cliente:
        resposta = cliente.consultar("dipirona")
        assert resposta.status == "ok"
        assert len(resposta.resultados) == 4
        assert resposta.melhor is not None

        comparacao = cliente.comparar(list(CESTA_DEMO))
        assert comparacao.ranking is not None
        assert len(comparacao.ranking) == 4

        ping = cliente.ping()
        assert ping.fontes == 4

        stats = cliente.stats()
        assert stats.consultas == 2
        assert stats.comparacoes == 1


def test_cliente_reconecta_apos_timeout() -> None:
    resposta = resposta_exemplo().model_dump(mode="json")

    class Handler(socketserver.BaseRequestHandler):
        contador = 0
        trava = threading.Lock()

        def handle(self) -> None:
            with Handler.trava:
                indice = Handler.contador
                Handler.contador += 1
            if indice == 0:
                time.sleep(1.5)
            try:
                self.request.sendall(codificar(resposta))
            except OSError:
                pass

    servidor = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    servidor.daemon_threads = True
    servidor.handle_error = lambda *_: None  # type: ignore[method-assign]
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    host, porta = cast("tuple[str, int]", servidor.server_address)
    cliente = ClienteAgregador(host, porta, timeout_s=0.5)
    try:
        with pytest.raises(TimeoutError):
            cliente.consultar("dipirona", timeout_s=0.1)
        segunda = cliente.consultar("dipirona", timeout_s=0.5)
        assert segunda.op == "consultar"
        assert len(segunda.resultados) == 2
    finally:
        cliente.fechar()
        servidor.shutdown()
        servidor.server_close()
        thread.join(timeout=2.0)
