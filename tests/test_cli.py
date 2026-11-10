from sd_tema5.cli import construir_parser, main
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
    args = parser.parse_args(["cliente", "--produtos", "arroz", "feijao", "--modo", "sequencial"])
    assert args.produtos == ["arroz", "feijao"]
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
