"""Infraestrutura compartilhada pelos testes de integracao."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from sd_tema5.agregador import (
    ConfiguracaoAgregador,
    FonteConfig,
    ServicoAgregador,
)
from sd_tema5.dados import FARMACIAS, gerar_bancos
from sd_tema5.farmacia import ConfiguracaoFarmacia, ServicoFarmacia


@dataclass
class Infra:
    agregador: ServicoAgregador
    farmacias: dict[str, ServicoFarmacia]


@contextmanager
def infra_temporaria(tmp_path: Path) -> Generator[Infra, None, None]:
    """Sobe quatro farmacias reais e um agregador em portas efemeras."""
    caminhos = gerar_bancos(tmp_path / "bancos", recriar=True)
    farmacias: dict[str, ServicoFarmacia] = {}
    agregador: ServicoAgregador | None = None
    try:
        for farmacia in FARMACIAS:
            servico = ServicoFarmacia(
                ConfiguracaoFarmacia(
                    nome=farmacia.nome,
                    caminho_banco=caminhos[farmacia.identificador],
                    porta=0,
                )
            )
            servico.iniciar()
            farmacias[farmacia.identificador] = servico

        fontes = [
            FonteConfig(
                nome=farmacia.nome,
                porta=farmacias[farmacia.identificador].endereco[1],
            )
            for farmacia in FARMACIAS
        ]
        agregador = ServicoAgregador(ConfiguracaoAgregador(porta=0, fontes=fontes))
        agregador.iniciar()
        yield Infra(agregador=agregador, farmacias=farmacias)
    finally:
        if agregador is not None:
            agregador.parar()
        for servico in farmacias.values():
            servico.parar()
