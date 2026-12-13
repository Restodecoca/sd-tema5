import asyncio
from collections.abc import Awaitable, Callable

import httpx2
import pytest

from backend.config import Politica, Servico, ler_servicos
from backend.consulta import ClienteServico, Resultado
from backend.registro import Registro

Responder = Callable[[httpx2.Request], Awaitable[httpx2.Response]]

ITEM = {"sku": "1", "nome": "Dorflex", "url": "https://loja.exemplo.com.br/p"}


def _ok() -> httpx2.Response:
    return httpx2.Response(200, json={"status": "sucesso", "resultados": [ITEM]})


class _Cenario:
    def __init__(self, *respostas: httpx2.Response | Exception | str, **politica: float) -> None:
        self.chamadas = 0
        self.esperas: list[float] = []
        self.agora = 0.0
        fila = list(respostas)

        async def responder(_pedido: httpx2.Request) -> httpx2.Response:
            self.chamadas += 1
            proxima = fila.pop(0) if fila else _ok()
            if isinstance(proxima, str):  # "lento": nunca responde a tempo
                await asyncio.sleep(10)
                return _ok()
            if isinstance(proxima, Exception):
                raise proxima
            return proxima

        async def dormir(segundos: float) -> None:
            self.esperas.append(segundos)

        self.registro = Registro()
        self.cliente = ClienteServico(
            Servico("a", "Loja A", "http://a"),
            Politica(timeout_s=politica.get("timeout_s", 1.0)),
            httpx2.AsyncClient(transport=httpx2.MockTransport(responder)),
            self.registro,
            relogio=lambda: self.agora,
            dormir=dormir,
        )

    def buscar(self) -> Resultado:
        return asyncio.run(self.cliente.buscar("dorflex", 10, "r1"))


def test_sucesso_na_primeira_tentativa() -> None:
    cenario = _Cenario()
    resultado = cenario.buscar()
    assert (resultado.situacao, len(resultado.tentativas), cenario.chamadas) == ("sucesso", 1, 1)
    assert resultado.itens[0].nome == "Dorflex"


def test_timeout_tenta_tres_vezes_com_intervalo_crescente() -> None:
    cenario = _Cenario("lento", "lento", "lento", timeout_s=0.01)
    resultado = cenario.buscar()
    assert (resultado.situacao, cenario.chamadas) == ("timeout", 3)
    assert cenario.esperas == [0.2, 0.4]
    assert cenario.registro.estatisticas("a")["timeouts"] == 3


def test_falha_passageira_se_recupera_na_segunda_tentativa() -> None:
    cenario = _Cenario(httpx2.Response(503, json={"erro": "fora do ar"}))
    resultado = cenario.buscar()
    assert resultado.situacao == "sucesso"
    assert [t["situacao"] for t in resultado.tentativas] == ["erro_http", "sucesso"]
    assert resultado.tentativas[0]["detalhe"] == "HTTP 503: fora do ar"
    assert cenario.cliente.circuito.falhas_seguidas == 0


def test_erro_de_conexao() -> None:
    erro = httpx2.ConnectError("recusada")
    assert _Cenario(erro, erro, erro).buscar().situacao == "erro_conexao"


@pytest.mark.parametrize(
    ("resposta", "situacao", "falhas"),
    [
        (
            httpx2.Response(422, json={"servico": "a", "status": "erro", "erro": "nome"}),
            "recusada",
            0,
        ),
        (
            httpx2.Response(404, json={"servico": "a", "status": "erro", "erro": "Not Found"}),
            "recusada",
            0,
        ),
        (httpx2.Response(200, text="<html>"), "resposta_invalida", 1),
        (httpx2.Response(200, json={"status": "erro"}), "resposta_invalida", 1),
    ],
)
def test_erros_que_nao_sao_repetidos(resposta: httpx2.Response, situacao: str, falhas: int) -> None:
    cenario = _Cenario(resposta)
    assert cenario.buscar().situacao == situacao
    assert cenario.chamadas == 1
    assert cenario.cliente.circuito.falhas_seguidas == falhas


@pytest.mark.parametrize(
    "resposta",
    [
        httpx2.Response(404, text="404 page not found"),  # Traefik com o conteiner parado
        httpx2.Response(404, json={"erro": "nao encontrado"}),
        httpx2.Response(403, text="<html>Forbidden</html>"),
    ],
)
def test_4xx_do_proxy_conta_como_servico_fora_do_ar(resposta: httpx2.Response) -> None:
    cenario = _Cenario(*[resposta for _ in range(5)])
    primeira = cenario.buscar()
    assert (primeira.situacao, len(primeira.tentativas)) == ("erro_http", 3)
    assert primeira.detalhe is not None and "proxy" in primeira.detalhe
    assert cenario.buscar().circuito == "aberto"


def test_circuito_abre_bloqueia_e_se_recupera() -> None:
    cenario = _Cenario(*[httpx2.Response(503) for _ in range(5)])
    assert cenario.buscar().circuito == "fechado"  # 3 falhas
    segunda = cenario.buscar()  # a 5a falha abre e interrompe as tentativas
    assert (segunda.circuito, len(segunda.tentativas), cenario.chamadas) == ("aberto", 2, 5)

    bloqueada = cenario.buscar()
    assert (bloqueada.situacao, bloqueada.tentativas, cenario.chamadas) == (
        "circuito_aberto",
        [],
        5,
    )

    cenario.agora = 15.0
    assert cenario.buscar().circuito == "fechado"
    mudancas = [e["para"] for e in cenario.registro.eventos() if e["tipo"] == "circuito"]
    assert mudancas == ["fechado", "meio_aberto", "aberto"]
    assert cenario.registro.estatisticas("a")["bloqueadas_pelo_circuito"] == 1


def test_teste_com_falha_nao_repete() -> None:
    cenario = _Cenario(*[httpx2.Response(503) for _ in range(6)])
    cenario.buscar()
    cenario.buscar()
    cenario.agora = 15.0
    resultado = cenario.buscar()
    assert (resultado.situacao, resultado.circuito, cenario.chamadas) == ("erro_http", "aberto", 6)


def test_ler_servicos() -> None:
    a, b = ler_servicos(" paguemenos=http://10.0.0.2:9200/ , b=http://b:1")
    assert (a.nome, a.url, b.nome) == ("Pague Menos", "http://10.0.0.2:9200", "b")


@pytest.mark.parametrize("texto", ["", "semurl", "a=ftp://x", "a=http://x,a=http://y"])
def test_ler_servicos_recusa(texto: str) -> None:
    with pytest.raises(ValueError):
        ler_servicos(texto)
