"""Permite executar com ``python -m pipelines.paguemenos``."""

from pipelines.paguemenos import SITE
from pipelines.vtex.cli import main

raise SystemExit(main(SITE))
