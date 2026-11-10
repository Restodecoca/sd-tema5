import json
import socket

import pytest

from sd_tema5.protocolo import (
    Conexao,
    ErroProtocolo,
    ErroRequisicao,
    codificar,
    decodificar,
    exigir_lista_texto,
    exigir_texto,
)


def test_codificar_decodificar_roundtrip_com_acentos() -> None:
    mensagem = {"op": "buscar", "produto": "Açúcar", "preco": 12.5}
    linha = codificar(mensagem)
    assert linha.endswith(b"\n")
    assert decodificar(linha[:-1]) == mensagem


def test_decodificar_rejeita_json_que_nao_e_objeto() -> None:
    with pytest.raises(ErroProtocolo):
        decodificar(b"[1, 2, 3]")


def test_decodificar_rejeita_json_invalido() -> None:
    with pytest.raises(ErroProtocolo):
        decodificar(b"{invalido}")


def test_decodificar_rejeita_linha_vazia() -> None:
    with pytest.raises(ErroProtocolo):
        decodificar(b"   ")


def test_conexao_recebe_mensagem_fragmentada() -> None:
    a, b = socket.socketpair()
    try:
        conexao = Conexao(a, timeout_s=1.0)
        payload = codificar({"op": "ping"})
        b.sendall(payload[:5])
        b.sendall(payload[5:])
        assert conexao.receber() == {"op": "ping"}
    finally:
        a.close()
        b.close()


def test_conexao_recebe_duas_mensagens_em_um_unico_envio() -> None:
    a, b = socket.socketpair()
    try:
        conexao = Conexao(a, timeout_s=1.0)
        b.sendall(codificar({"n": 1}) + codificar({"n": 2}))
        assert conexao.receber() == {"n": 1}
        assert conexao.receber() == {"n": 2}
    finally:
        a.close()
        b.close()


def test_conexao_rejeita_mensagem_acima_do_limite() -> None:
    a, b = socket.socketpair()
    try:
        conexao = Conexao(a, timeout_s=1.0, max_mensagem=10)
        b.sendall(json.dumps({"campo": "x" * 50}).encode() + b"\n")
        with pytest.raises(ErroProtocolo):
            conexao.receber()
    finally:
        a.close()
        b.close()


def test_conexao_receber_apos_fechamento_gera_erro() -> None:
    a, b = socket.socketpair()
    try:
        conexao = Conexao(a, timeout_s=1.0)
        b.close()
        with pytest.raises(ErroProtocolo):
            conexao.receber()
    finally:
        a.close()


def test_conexao_ajusta_timeout_em_conexoes_reutilizadas() -> None:
    a, b = socket.socketpair()
    try:
        conexao = Conexao(a, timeout_s=1.0)
        conexao.ajustar_timeout(0.01)
        with pytest.raises(TimeoutError):
            conexao.receber()
    finally:
        a.close()
        b.close()


def test_exigir_texto_remove_espacos() -> None:
    assert exigir_texto({"produto": "  arroz  "}, "produto") == "arroz"


@pytest.mark.parametrize("valor", [None, "", "   ", 42])
def test_exigir_texto_rejeita_valores_invalidos(valor: object) -> None:
    with pytest.raises(ErroRequisicao):
        exigir_texto({"produto": valor}, "produto")


def test_exigir_texto_rejeita_campo_ausente() -> None:
    with pytest.raises(ErroRequisicao):
        exigir_texto({}, "produto")


def test_exigir_lista_texto_aceita_e_normaliza_itens() -> None:
    assert exigir_lista_texto({"produtos": [" arroz ", "feijão"]}, "produtos") == [
        "arroz",
        "feijão",
    ]


@pytest.mark.parametrize("valor", [None, [], "arroz", [1, 2], ["arroz", ""]])
def test_exigir_lista_texto_rejeita_valores_invalidos(valor: object) -> None:
    with pytest.raises(ErroRequisicao):
        exigir_lista_texto({"produtos": valor}, "produtos")
