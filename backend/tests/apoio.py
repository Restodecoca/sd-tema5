import asyncio
from typing import Any

from backend.registro import ErroDestino


class DestinoFalso:
    """Destino em memoria, com o 'banco' que pode cair e voltar."""

    def __init__(self) -> None:
        self.caido = False
        self.linhas: list[dict[str, Any]] = []
        self.gravacoes = 0
        self.purgas: list[int] = []
        self.fechado = False
        self.demora_s = 0.0

    async def gravar(self, eventos: list[dict[str, Any]]) -> None:
        if self.demora_s:
            await asyncio.sleep(self.demora_s)
        if self.caido:
            raise ErroDestino("banco fora do ar")
        self.gravacoes += 1
        self.linhas.extend(e for e in eventos if e not in self.linhas)

    async def listar(
        self, limite: int, servico: str | None, apenas_falhas: bool
    ) -> list[dict[str, Any]]:
        if self.caido:
            raise ErroDestino("banco fora do ar")
        achados = [
            e
            for e in reversed(self.linhas)
            if (servico is None or e["servico"] == servico)
            and not (apenas_falhas and e.get("situacao") == "sucesso")
        ]
        return achados[:limite]

    async def verificar(self) -> None:
        if self.caido:
            raise ErroDestino("banco fora do ar")

    async def purgar(self, dias: int) -> None:
        self.purgas.append(dias)

    async def fechar(self) -> None:
        self.fechado = True


async def esperar(condicao: Any, segundos: float = 3.0) -> bool:
    """Espera ``condicao()`` ficar verdadeira (para o laco em segundo plano)."""
    limite = asyncio.get_running_loop().time() + segundos
    while asyncio.get_running_loop().time() < limite:
        if condicao():
            return True
        await asyncio.sleep(0.01)
    return False
