"""Permite executar com ``python -m pipelines.drogariaspacheco``."""

from pipelines.drogariaspacheco import SITE
from pipelines.drogariaspacheco.extracao import extrair_produto
from pipelines.vtex.cli import main

raise SystemExit(main(SITE, extrator=extrair_produto))
