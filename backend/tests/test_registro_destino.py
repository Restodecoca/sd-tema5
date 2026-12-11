import asyncio

from backend.registro import Registro
from backend.tests.apoio import DestinoFalso, esperar


def _registro(destino: DestinoFalso, **kw: float) -> Registro:
    return Registro(destino=destino, intervalo_s=0.01, espera_maxima_s=0.05, **kw)  # type: ignore[arg-type]


def _eventos(registro: Registro, quantos: int, servico: str = "a") -> None:
    for i in range(quantos):
        registro.circuito(servico, "fechado", "aberto", f"motivo {i}")


def test_com_o_banco_fora_os_eventos_esperam_na_fila_e_seguem_em_ordem() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino)
        destino.caido = True
        _eventos(registro, 3)
        assert await registro.sincronizar() is False
        assert (await registro.situacao_do_banco())["pendentes"] == 3
        destino.caido = False
        assert await registro.sincronizar() is True
        assert [e["motivo"] for e in destino.linhas] == ["motivo 0", "motivo 1", "motivo 2"]
        assert (await registro.situacao_do_banco())["pendentes"] == 0

    asyncio.run(roteiro())


def test_fila_limitada_descarta_os_mais_antigos_e_conta() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino, pendentes_max=3)
        destino.caido = True
        _eventos(registro, 5)
        destino.caido = False
        await registro.sincronizar()
        assert [e["motivo"] for e in destino.linhas] == ["motivo 2", "motivo 3", "motivo 4"]
        assert (await registro.situacao_do_banco())["perdidos"] == 2

    asyncio.run(roteiro())


def test_listar_cai_para_a_memoria_quando_o_banco_cai() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino)
        _eventos(registro, 2)
        eventos, fonte = await registro.listar()
        assert (fonte, len(eventos)) == ("postgres", 2)
        destino.caido = True
        eventos, fonte = await registro.listar()
        assert (fonte, len(eventos)) == ("memoria", 2)

    asyncio.run(roteiro())


def test_listar_inclui_o_que_ainda_nao_foi_gravado() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino)  # laco nao iniciado: tudo esta na fila
        _eventos(registro, 2)
        assert destino.linhas == []
        eventos, _ = await registro.listar(servico="a")
        assert len(eventos) == 2

    asyncio.run(roteiro())


def test_laco_grava_em_segundo_plano_e_recupera_sozinho() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino)
        destino.caido = True
        await registro.iniciar()
        _eventos(registro, 2)
        await asyncio.sleep(0.1)  # o laco tenta e falha, com espera crescente
        assert destino.linhas == []
        destino.caido = False
        assert await esperar(lambda: len(destino.linhas) == 2)
        await registro.parar()
        assert destino.fechado

    asyncio.run(roteiro())


def test_na_primeira_volta_confere_o_banco_e_limpa_eventos_antigos() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino, retencao_dias=7)
        await registro.iniciar()
        assert await esperar(lambda: destino.purgas == [7])
        await registro.parar()

    asyncio.run(roteiro())


def test_parar_grava_o_que_sobrou() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        registro = _registro(destino)
        await registro.iniciar()
        _eventos(registro, 3)
        await registro.parar()
        assert len(destino.linhas) == 3

    asyncio.run(roteiro())


def test_gravacao_lenta_cancelada_nao_perde_o_lote() -> None:
    async def roteiro() -> None:
        destino = DestinoFalso()
        destino.demora_s = 0.5
        registro = _registro(destino)
        _eventos(registro, 1)
        assert await registro.sincronizar(0.05) is False  # estourou o prazo
        assert (await registro.situacao_do_banco())["pendentes"] == 1
        destino.demora_s = 0.0
        assert await registro.sincronizar() is True
        assert len(destino.linhas) == 1

    asyncio.run(roteiro())


def test_sem_destino_nada_muda() -> None:
    async def roteiro() -> None:
        registro = Registro()
        registro.circuito("a", "fechado", "aberto", "x")
        assert await registro.sincronizar() is True
        assert (await registro.listar())[1] == "memoria"
        assert await registro.situacao_do_banco() == {"configurado": False}
        await registro.iniciar()
        await registro.parar()

    asyncio.run(roteiro())
