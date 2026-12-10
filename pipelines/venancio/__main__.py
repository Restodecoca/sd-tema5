"""Permite executar com ``python -m pipelines.venancio``."""

from pipelines.venancio import SITE
from pipelines.vtex.cli import main

raise SystemExit(main(SITE))
