from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.apoio import Infra, infra_temporaria


@pytest.fixture
def infra(tmp_path: Path) -> Iterator[Infra]:
    with infra_temporaria(tmp_path) as valor:
        yield valor
