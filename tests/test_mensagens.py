import pytest

from sd_tema5.mensagens import (
    BuscaFarmacia,
    Comparar,
    Consultar,
    ErroRequisicao,
    Ping,
    validar_requisicao_agregador,
    validar_requisicao_farmacia,
)


def test_validar_busca_aplica_valores_padrao() -> None:
    requisicao = validar_requisicao_farmacia({"op": "buscar", "produto": "  arroz  "})
    assert isinstance(requisicao, BuscaFarmacia)
    assert requisicao.produto == "arroz"
    assert requisicao.limite == 20


def test_validar_busca_aceita_limite() -> None:
    requisicao = validar_requisicao_farmacia({"op": "buscar", "produto": "arroz", "limite": 5})
    assert isinstance(requisicao, BuscaFarmacia)
    assert requisicao.limite == 5


@pytest.mark.parametrize(
    "mensagem",
    [
        {},
        {"op": "buscar"},
        {"op": "buscar", "produto": ""},
        {"op": "buscar", "produto": "   "},
        {"op": "buscar", "produto": "x" * 201},
        {"op": "buscar", "produto": "arroz", "limite": 0},
        {"op": "buscar", "produto": "arroz", "limite": 101},
        {"op": "buscar", "produto": 42},
        {"op": "desconhecida"},
        {"op": "buscar", "produto": "arroz", "extra": True},
    ],
)
def test_validar_busca_rejeita_mensagens_invalidas(mensagem: dict[str, object]) -> None:
    with pytest.raises(ErroRequisicao):
        validar_requisicao_farmacia(mensagem)


def test_validar_ping() -> None:
    requisicao = validar_requisicao_farmacia({"op": "ping"})
    assert isinstance(requisicao, Ping)


def test_validar_consulta_aplica_modo_padrao() -> None:
    requisicao = validar_requisicao_agregador({"op": "consultar", "produto": "arroz"})
    assert isinstance(requisicao, Consultar)
    assert requisicao.modo == "concorrente"
    assert requisicao.timeout_s == 2.0


def test_validar_consulta_aceita_modo_sequencial() -> None:
    requisicao = validar_requisicao_agregador(
        {"op": "consultar", "produto": "arroz", "modo": "sequencial", "timeout_s": 0.5}
    )
    assert isinstance(requisicao, Consultar)
    assert requisicao.modo == "sequencial"
    assert requisicao.timeout_s == 0.5


def test_validar_comparacao_de_lista() -> None:
    requisicao = validar_requisicao_agregador({"op": "comparar", "produtos": [" arroz ", "feijão"]})
    assert isinstance(requisicao, Comparar)
    assert requisicao.produtos == ["arroz", "feijão"]


@pytest.mark.parametrize(
    "mensagem",
    [
        {"op": "consultar", "produto": "arroz", "modo": "paralelo"},
        {"op": "consultar", "produto": "arroz", "timeout_s": 0},
        {"op": "consultar", "produto": "arroz", "timeout_s": 100},
        {"op": "comparar", "produtos": []},
        {"op": "comparar", "produtos": ["arroz", ""]},
        {"op": "comparar", "produtos": ["arroz"] * 11},
        {"op": "comparar", "produtos": "arroz"},
        {"op": "ping", "extra": 1},
    ],
)
def test_validar_requisicoes_do_agregador_rejeitam_invalidos(
    mensagem: dict[str, object],
) -> None:
    with pytest.raises(ErroRequisicao):
        validar_requisicao_agregador(mensagem)


def test_comparar_aceita_quantidades_e_filtros() -> None:
    requisicao = validar_requisicao_agregador(
        {
            "op": "comparar",
            "produtos": ["dipirona", "soro"],
            "quantidades": [2, 3],
            "categoria": "medicamentos",
            "somente_estoque": True,
        }
    )
    assert isinstance(requisicao, Comparar)
    assert requisicao.quantidades == [2, 3]
    assert requisicao.categoria == "medicamentos"
    assert requisicao.somente_estoque is True
    assert requisicao.ordenar == "preco"


@pytest.mark.parametrize(
    "extra",
    [
        {"quantidades": [1]},
        {"quantidades": [0, 1]},
        {"quantidades": [1, 1000]},
        {"ordenar": "cor"},
        {"categoria": "  "},
    ],
)
def test_comparar_rejeita_quantidades_e_filtros_invalidos(extra: dict[str, object]) -> None:
    with pytest.raises(ErroRequisicao):
        validar_requisicao_agregador({"op": "comparar", "produtos": ["dipirona", "soro"], **extra})


def test_consultar_aceita_criterio_de_ordenacao() -> None:
    requisicao = validar_requisicao_agregador(
        {"op": "consultar", "produto": "dipirona", "ordenar": "estoque"}
    )
    assert isinstance(requisicao, Consultar)
    assert requisicao.ordenar == "estoque"
