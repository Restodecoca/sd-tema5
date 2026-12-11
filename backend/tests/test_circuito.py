from backend.circuito import CircuitBreaker, Permissao


class _Relogio:
    agora = 0.0

    def __call__(self) -> float:
        return self.agora


def _circuito(relogio: _Relogio, mudancas: list[str] | None = None) -> CircuitBreaker:
    def anotar(de: str, para: str, _motivo: str) -> None:
        if mudancas is not None:
            mudancas.append(f"{de}>{para}")

    return CircuitBreaker(3, 10.0, relogio=relogio, ao_mudar=anotar)


def _permitir(circuito: CircuitBreaker) -> Permissao:
    permissao = circuito.permitir()
    assert permissao is not None
    return permissao


def _estado(circuito: CircuitBreaker) -> str:
    # Sem isto o mypy supoe que o estado nao muda entre duas verificacoes.
    return circuito.estado


def _falhar(circuito: CircuitBreaker, vezes: int) -> None:
    for _ in range(vezes):
        circuito.falha(_permitir(circuito))


def test_abre_no_limite_e_sucesso_zera_a_contagem() -> None:
    circuito = _circuito(_Relogio())
    _falhar(circuito, 2)
    circuito.sucesso(_permitir(circuito))
    _falhar(circuito, 2)
    assert _estado(circuito) == "fechado"
    _falhar(circuito, 1)
    assert _estado(circuito) == "aberto"
    assert circuito.permitir() is None


def test_meio_aberto_aceita_um_teste_e_fecha_se_der_certo() -> None:
    relogio, mudancas = _Relogio(), list[str]()
    circuito = _circuito(relogio, mudancas)
    _falhar(circuito, 3)
    relogio.agora = 9.9
    assert circuito.permitir() is None
    relogio.agora = 10.0
    teste = _permitir(circuito)
    assert teste.teste
    assert circuito.permitir() is None  # so um teste por vez
    circuito.sucesso(teste)
    assert _estado(circuito) == "fechado"
    assert mudancas == ["fechado>aberto", "aberto>meio_aberto", "meio_aberto>fechado"]


def test_teste_com_falha_reabre_e_reinicia_o_prazo() -> None:
    relogio = _Relogio()
    circuito = _circuito(relogio)
    _falhar(circuito, 3)
    relogio.agora = 10.0
    _falhar(circuito, 1)
    assert _estado(circuito) == "aberto"
    assert circuito.nova_tentativa_em() == 10.0


def test_resultado_atrasado_nao_muda_o_circuito() -> None:
    relogio = _Relogio()
    circuito = _circuito(relogio)
    antiga = _permitir(circuito)
    _falhar(circuito, 3)
    circuito.sucesso(antiga)
    assert _estado(circuito) == "aberto"
    relogio.agora = 5.0
    circuito.falha(antiga)
    assert circuito.nova_tentativa_em() == 5.0


def test_teste_descartado_libera_a_vaga() -> None:
    relogio = _Relogio()
    circuito = _circuito(relogio)
    _falhar(circuito, 3)
    relogio.agora = 10.0
    circuito.descartar(_permitir(circuito))
    assert circuito.permitir() is not None
