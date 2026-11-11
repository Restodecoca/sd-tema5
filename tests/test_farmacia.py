import socket
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import cast

import pytest

from sd_tema5.banco import ProdutoSeed, criar_banco
from sd_tema5.farmacia import ConfiguracaoFarmacia, ServicoFarmacia
from sd_tema5.protocolo import Conexao, ErroProtocolo


def produtos() -> list[ProdutoSeed]:
    return [
        ProdutoSeed("Arroz Integral 1kg", "alimentos", 890, 7),
        ProdutoSeed("Arroz Branco Tipo 1 5kg", "alimentos", 2490, 12),
        ProdutoSeed("Dipirona Monoidratada 500mg 20cp", "medicamentos", 499, 40),
    ]


@pytest.fixture
def farmacia(tmp_path: Path) -> Iterator[ServicoFarmacia]:
    caminho = tmp_path / "farmacia.db"
    criar_banco(caminho, produtos(), farmacia_nome="Farmácia Teste")
    servico = ServicoFarmacia(
        ConfiguracaoFarmacia(nome="Farmácia Teste", caminho_banco=caminho, porta=0)
    )
    servico.iniciar()
    yield servico
    servico.parar()


def enviar(servico: ServicoFarmacia, mensagem: dict[str, object]) -> dict[str, object]:
    with Conexao.conectar(*servico.endereco, timeout_s=2.0) as conexao:
        conexao.enviar(mensagem)
        return conexao.receber()


def resultados(resposta: dict[str, object]) -> list[dict[str, object]]:
    valor = resposta["resultados"]
    assert isinstance(valor, list)
    itens = cast("list[object]", valor)
    return [cast("dict[str, object]", item) for item in itens]


def test_busca_retorna_resultados_ordenados_por_preco(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "buscar", "produto": "arroz"})
    assert resposta["status"] == "ok"
    assert resposta["op"] == "buscar"
    assert resposta["fonte"] == "Farmácia Teste"
    assert resposta["produto"] == "arroz"
    assert [item["preco_centavos"] for item in resultados(resposta)] == [890, 2490]
    assert isinstance(resposta["tempo_ms"], float)


def test_busca_sem_resultado_retorna_lista_vazia(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "buscar", "produto": "inexistente"})
    assert resposta["status"] == "ok"
    assert resultados(resposta) == []


def test_busca_respeita_limite(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "buscar", "produto": "arroz", "limite": 1})
    itens = resultados(resposta)
    assert len(itens) == 1
    assert itens[0]["nome"] == "Arroz Integral 1kg"


def test_ping(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "ping"})
    assert resposta["status"] == "ok"
    assert resposta["op"] == "ping"
    assert resposta["fonte"] == "Farmácia Teste"


def test_info_traz_quantidade_de_produtos(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "info"})
    assert resposta["status"] == "ok"
    assert resposta["produtos"] == 3
    assert resposta["latencia_ms"] == 0.0


def test_requisicao_invalida_retorna_erro_e_mantem_conexao(farmacia: ServicoFarmacia) -> None:
    with Conexao.conectar(*farmacia.endereco, timeout_s=2.0) as conexao:
        conexao.enviar({"op": "buscar"})
        erro = conexao.receber()
        assert erro["status"] == "erro"
        assert erro["codigo"] == "requisicao_invalida"
        assert "produto" in str(erro["erro"])

        conexao.enviar({"op": "ping"})
        assert conexao.receber()["status"] == "ok"


def test_operacao_desconhecida_retorna_erro(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "desconhecida"})
    assert resposta["status"] == "erro"
    assert resposta["codigo"] == "requisicao_invalida"


def test_json_invalido_retorna_erro_e_fecha_conexao(farmacia: ServicoFarmacia) -> None:
    bruto = socket.create_connection(farmacia.endereco, timeout=2.0)
    try:
        conexao = Conexao(bruto, timeout_s=2.0)
        bruto.sendall(b"{invalido}\n")
        erro = conexao.receber()
        assert erro["status"] == "erro"
        assert erro["codigo"] == "protocolo"
        with pytest.raises(ErroProtocolo):
            conexao.receber()
    finally:
        bruto.close()


def test_latencia_artificial_e_contabilizada(farmacia: ServicoFarmacia) -> None:
    farmacia.latencia_ms = 30.0
    resposta = enviar(farmacia, {"op": "buscar", "produto": "dipirona"})
    tempo = resposta["tempo_ms"]
    assert isinstance(tempo, float)
    assert tempo >= 25.0


def test_atende_multiplas_conexoes_simultaneas(farmacia: ServicoFarmacia) -> None:
    def consultar(_: int) -> bool:
        resposta = enviar(farmacia, {"op": "buscar", "produto": "arroz"})
        return resposta["status"] == "ok" and len(resultados(resposta)) == 2

    with ThreadPoolExecutor(max_workers=8) as executor:
        resultados_consulta = list(executor.map(consultar, range(16)))
    assert all(resultados_consulta)


def test_parar_servico_libera_porta(farmacia: ServicoFarmacia) -> None:
    porta = farmacia.endereco[1]
    farmacia.parar()
    with pytest.raises(OSError):
        Conexao.conectar("127.0.0.1", porta, timeout_s=0.2)


def test_busca_aplica_ordenacao_e_filtros(farmacia: ServicoFarmacia) -> None:
    por_nome = enviar(farmacia, {"op": "buscar", "produto": "arroz", "ordenar": "nome"})
    assert [item["nome"] for item in resultados(por_nome)] == [
        "Arroz Branco Tipo 1 5kg",
        "Arroz Integral 1kg",
    ]
    por_estoque = enviar(farmacia, {"op": "buscar", "produto": "arroz", "ordenar": "estoque"})
    assert [item["estoque"] for item in resultados(por_estoque)] == [12, 7]
    vazio = enviar(farmacia, {"op": "buscar", "produto": "arroz", "categoria": "higiene"})
    assert resultados(vazio) == []


def test_criterio_invalido_retorna_erro_de_requisicao(farmacia: ServicoFarmacia) -> None:
    resposta = enviar(farmacia, {"op": "buscar", "produto": "arroz", "ordenar": "cor"})
    assert resposta["status"] == "erro"
    assert resposta["codigo"] == "requisicao_invalida"


def test_jitter_varia_a_latencia_de_cada_busca(tmp_path: Path) -> None:
    caminho = tmp_path / "jitter.db"
    criar_banco(caminho, produtos(), farmacia_nome="Farmácia Jitter")
    servico = ServicoFarmacia(
        ConfiguracaoFarmacia(caminho_banco=caminho, porta=0, latencia_ms=0.0, jitter_ms=40.0)
    )
    servico.iniciar()
    try:
        tempos = [
            cast("float", enviar(servico, {"op": "buscar", "produto": "arroz"})["tempo_ms"])
            for _ in range(20)
        ]
    finally:
        servico.parar()
    assert max(tempos) > 1.0  # alguma busca recebeu atraso positivo
    assert max(tempos) < 200.0  # e o atraso fica limitado pelo jitter
    assert len({round(tempo) for tempo in tempos}) > 1  # nem todas iguais
