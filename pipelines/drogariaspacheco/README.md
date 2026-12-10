# Pipeline Drogarias Pacheco

Monitora os preços de <https://www.drogariaspacheco.com.br/>. Diferente da Pague Menos e da
Extrafarma, este site usa o **VTEX legado** (CMS Portal): as páginas de produto **não têm
JSON-LD**, então esta pasta tem um extrator próprio. O resto do motor é a base comum em
[`../vtex/`](../vtex/) (sitemap, coleta educada, SQLite, servidor TCP, CLI).

## O que é específico daqui

| Arquivo | Papel |
| --- | --- |
| `__init__.py` | `SITE`: domínio, nome e porta padrão (9202) |
| `extracao.py` | lê `var skuJson_0 = {...}` (nome, SKUs, `bestPrice` em centavos, vendedor, imagem), `productEans`, `productBrandName` e a meta description |
| `__main__.py` | liga o `SITE` ao extrator próprio |

Detalhes do formato:

- A chave do produto (`sku` no banco) é o **`productId`**, estável mesmo com variações.
  Em produtos com vários SKUs vale o **menor preço entre os disponíveis**.
- `bestPrice` já vem em centavos. Itens indisponíveis chegam com `999987600`
  (R$ 9.999.876,00), o placeholder do VTEX legado. Valores a partir de R$ 100.000,00
  viram **"sem preço"** (`preco_centavos = NULL`), para não contaminar o histórico.

## Uso

```bash
uv run python -m pipelines.drogariaspacheco coletar --limite 50
uv run python -m pipelines.drogariaspacheco servir        # porta 9202
uv run python -m pipelines.drogariaspacheco consultar --termo dipirona
```

O sitemap tem 86 shards `product-N.xml` de 1000 produtos; `--shards N` escolhe quantos
ler. Banco em `dados/drogariaspacheco.sqlite`. Demais opções e o protocolo TCP:
[`../paguemenos/README.md`](../paguemenos/README.md).

## Conduta

Robots.txt lido e respeitado (bloqueia `/Busca/`, `/checkout/`, `/account/` etc.), apenas
sitemaps e páginas `/<slug>/p`, 1 requisição por segundo, e 403/429 encerram o ciclo.

## Testes

```bash
uv run pytest pipelines/drogariaspacheco -q
```

Usam páginas no formato real, reduzidas, e não acessam a rede.

## Limitações

- O extrator depende do nome `skuJson_0` do VTEX legado. Se o site migrar de plataforma,
  as páginas passam a falhar com `sem skuJson` (aparece na tabela `erros`).
- Preço por loja/CEP não é coletado.
