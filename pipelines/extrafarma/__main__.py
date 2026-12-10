"""Permite executar com ``python -m pipelines.extrafarma``."""

from pipelines.extrafarma import SITE
from pipelines.vtex.cli import main

raise SystemExit(main(SITE))
