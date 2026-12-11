from pathlib import Path

from pipelines.vtex.gtin import gtin_valido
from pipelines.vtex.sitemap import descobrir
from pipelines.vtex.termos import filtro_por_termos, ler_termos
from pipelines.vtex.tests.apoio import (
    BASE,
    SITE,
    FetcherFalso,
    sitemap_indice,
    sitemap_urls,
)


def test_filtro_exige_todas_as_palavras_do_termo() -> None:
    aceita = filtro_por_termos(["Dipirona 500 mg", "soro fisiológico"])
    assert aceita is not None
    assert aceita(f"{BASE}/dipirona-monoidratada-500mg-ems/p")
    assert aceita(f"{BASE}/dipirona-500-mg-10-comprimidos/p")
    assert aceita(f"{BASE}/soro-fisiologico-0-9-500ml/p")
    assert not aceita(f"{BASE}/dipirona-1g-10-comprimidos/p")
    assert not aceita(f"{BASE}/soro-nasal/p")


def test_sem_termos_nao_ha_filtro() -> None:
    assert filtro_por_termos([]) is None
    assert filtro_por_termos(["  "]) is None


def test_ler_termos_ignora_comentarios(tmp_path: Path) -> None:
    arquivo = tmp_path / "t.txt"
    arquivo.write_text("# cabecalho\ndorflex  # analgesico\n\nneosaldina\n")
    assert ler_termos(arquivo) == ["dorflex", "neosaldina"]


def test_descobrir_filtra_antes_do_limite_em_todos_os_shards() -> None:
    fetcher = FetcherFalso(
        {
            f"{BASE}/sitemap.xml": sitemap_indice("product-0", "product-1", "product-2"),
            f"{BASE}/sitemap/product-0.xml": sitemap_urls("shampoo", "dorflex-10"),
            # product-1 falha: os demais shards continuam valendo
            f"{BASE}/sitemap/product-2.xml": sitemap_urls("dorflex-36"),
        }
    )
    filtro = filtro_por_termos(["dorflex"])
    urls = descobrir(fetcher, SITE, shards=None, limite=5, filtro=filtro)
    assert urls == [f"{BASE}/dorflex-10/p", f"{BASE}/dorflex-36/p"]


def test_gtin_valido_recusa_codigo_interno() -> None:
    assert gtin_valido("7891058017149") == "7891058017149"
    for interno in ("00007536", "00000006", "00043039", "7891058017140", "43039", "abc", None):
        assert gtin_valido(interno) is None
