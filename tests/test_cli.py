import pytest

from sd_tema5.cli import construir_parser, main
from sd_tema5.cliente import analisar_produto
from tests.apoio import Infra


def test_parser_farmacia_aplica_defaults() -> None:
    parser = construir_parser()
    args = parser.parse_args(["farmacia", "--identificador", "a"])
    assert args.identificador == "a"
    assert args.porta == 9101
    assert args.latencia_ms == 0.0


def test_parser_agregador_aceita_fontes_repetidas() -> None:
    parser = construir_parser()
    args = parser.parse_args(
        [
            "agregador",
            "--fonte",
            "A=127.0.0.1:9101",
            "--fonte",
            "B=127.0.0.1:9102",
        ]
    )
    assert args.fonte == ["A=127.0.0.1:9101", "B=127.0.0.1:9102"]


def test_parser_cliente_aceita_lista_de_produtos() -> None:
    parser = construir_parser()
    args = parser.parse_args(["cliente", "--produtos", "dipirona", "soro", "--modo", "sequencial"])
    assert args.produtos == ["dipirona", "soro"]
    assert args.modo == "sequencial"


def test_main_cliente_consulta_agregador(infra: Infra, capsys: object) -> None:
    host, porta = infra.agregador.endereco
    codigo = main(
        [
            "cliente",
            "--host",
            host,
            "--porta",
            str(porta),
            "--produto",
            "dipirona",
        ]
    )
    assert codigo == 0


def test_analisar_produto_com_e_sem_quantidade() -> None:
    assert analisar_produto("dipirona") == ("dipirona", 1)
    assert analisar_produto("dipirona:3") == ("dipirona", 3)
    assert analisar_produto(" soro fisiologico : 2 ") == ("soro fisiologico", 2)


@pytest.mark.parametrize("texto", ["dipirona:0", "dipirona:x", ":2", "dipirona:-1"])
def test_analisar_produto_rejeita_quantidade_invalida(texto: str) -> None:
    with pytest.raises(ValueError):
        analisar_produto(texto)


def test_main_cliente_compara_cesta_com_quantidades(
    infra: Infra, capsys: pytest.CaptureFixture[str]
) -> None:
    host, porta = infra.agregador.endereco
    codigo = main(
        ["cliente", "--host", host, "--porta", str(porta), "--produtos", "dipirona:3", "soro:2"]
    )
    saida = capsys.readouterr().out
    assert codigo == 0
    assert "Qtd" in saida
    assert "dipirona" in saida


def test_main_cliente_ordena_por_estoque_e_filtra(
    infra: Infra, capsys: pytest.CaptureFixture[str]
) -> None:
    host, porta = infra.agregador.endereco
    codigo = main(
        [
            "cliente",
            "--host",
            host,
            "--porta",
            str(porta),
            "--produto",
            "protetor",
            "--ordenar",
            "estoque",
            "--categoria",
            "higiene",
            "--em-estoque",
        ]
    )
    assert codigo == 0
    assert "Estoque" in capsys.readouterr().out
