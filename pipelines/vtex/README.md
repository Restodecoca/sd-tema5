# Base VTEX

Motor genérico dos pipelines de farmácias que rodam na plataforma VTEX. Cada farmácia
tem a sua pasta (`pipelines/<farmacia>/`) e fornece apenas um `SiteVtex` (nome, domínio,
porta padrão); todo o resto vem daqui.

| Módulo | Papel |
| --- | --- |
| `coleta.py` | `SiteVtex`, `HttpFetcher` (taxa limitada, robots.txt, retentativas) e `url_permitida` |
| `sitemap.py` | `sitemap.xml` → shards `product-N.xml` → URLs `/<slug>/p` |
| `termos.py`, `normalizacao.py` | coleta dirigida: filtra as URLs pelos nomes de `../termos.txt` |
| `gtin.py` | valida o código de barras usado para casar produtos entre lojas |
| `extracao.py` | extrator padrão: JSON-LD `schema.org/Product` → `ProdutoColetado` (preço em centavos; EAN do estado da página, quando houver) |
| `repositorio.py` | contrato `Repositorio` (o que o pipeline e o servidor exigem do banco) |
| `armazenamento.py` | implementação SQLite (padrão local): `produtos`, `precos` (histórico), `erros`, `ciclos` |
| `postgres.py` | implementação PostgreSQL com pool de conexões; um *schema* por loja |
| `cache.py` | `RepositorioComCache`: cache Redis em volta de qualquer repositório, com invalidação por versão |
| `fabrica.py` | `criar_repositorio`: escolhe SQLite ou Postgres (`DATABASE_URL`) e liga o Redis (`REDIS_URL`) |
| `pipeline.py` | `executar_ciclo`: descobrir → coletar → extrair → carregar; o extrator é plugável |
| `api.py` | API REST/JSON do serviço (FastAPI) |
| `falhas.py` | simulação de atraso, indisponibilidade, falhas intermitentes e recuperação |
| `agendador.py` | ciclos de coleta periódicos |
| `cli.py` | `main(site, extrator=...)`: subcomandos `coletar`, `servir`, `consultar`, `falha`; trata SIGTERM do `docker stop` |

## Adicionar uma nova farmácia VTEX

1. Criar `pipelines/<nome>/` com `__init__.py` (`SITE = SiteVtex(nome=..., host=..., porta_padrao=...)`),
   `__main__.py` (`raise SystemExit(main(SITE))`) e `tests/`.
2. Antes de codar, conferir: `robots.txt`, `sitemap.xml` e o JSON-LD de uma página de produto.
3. Se a página não tiver JSON-LD (como o VTEX legado das Drogarias Pacheco), escrever um
   `extracao.py` na pasta da farmácia com a função `(html, url) -> ProdutoColetado` e passá-la
   em `main(SITE, extrator=...)`. Ver `pipelines/drogariaspacheco/`.
4. Se a loja **não** for VTEX, o sitemap ou o `/<slug>/p` não servirem, criar um pipeline
   próprio em vez de forçar esta base.

## Farmácias

| Pasta | Site | Plataforma | Extrator |
| --- | --- | --- | --- |
| `paguemenos/` | www.paguemenos.com.br | VTEX IO | JSON-LD (padrão) |
| `extrafarma/` | www.extrafarma.com.br | VTEX IO | JSON-LD (padrão) |
| `drogariaspacheco/` | www.drogariaspacheco.com.br | VTEX legado | `skuJson` (próprio) |
| `venancio/` | www.drogariavenancio.com.br | VTEX | JSON-LD (padrão) |

Farmácias que bloqueiam clientes automatizados (como o Drogasil, que responde 403) ficam
fora: o pipeline não tenta contornar bloqueios.
