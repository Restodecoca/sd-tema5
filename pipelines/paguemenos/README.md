# Pipeline Pague Menos

Pipeline de dados que monitora os preços do site <https://www.paguemenos.com.br/>
(plataforma VTEX). Cada farmácia terá o seu próprio pipeline em `pipelines/<farmacia>/`.

## Estrutura

Esta pasta contém só o que é **específico** da Pague Menos: o domínio e as portas
(`__init__.py`), o ponto de entrada (`__main__.py`) e os testes com uma página real.
O motor (coleta, sitemap, extração, SQLite, API REST e CLI) é a base VTEX comum em
[`../vtex/`](../vtex/), compartilhada com as outras farmácias VTEX.

```text
sitemap.xml ─▶ descobrir ─▶ coletar ─▶ extrair ─▶ normalizar ─▶ carregar (SQLite)
```

O histórico só ganha uma linha quando o **preço ou a disponibilidade mudam**.

## Uso

Na raiz do repositório:

```bash
# um ciclo e sai (50 produtos, 1 requisição por segundo)
uv run python -m pipelines.paguemenos coletar --limite 50

# servidor: ciclo imediato e depois a cada 6 h; consultas na porta 9200
uv run python -m pipelines.paguemenos servir --limite 200 --porta 9200

# em outro terminal
uv run python -m pipelines.paguemenos consultar --porta 9200                 # status
uv run python -m pipelines.paguemenos consultar --porta 9200 --termo dipirona
uv run python -m pipelines.paguemenos consultar --porta 9200 --sku 00007536  # histórico
```

O banco fica em `dados/paguemenos.sqlite` (ignorado pelo git). Opções úteis:
`--shards N` (quantos arquivos de sitemap ler; cada um tem milhares de produtos),
`--ttl-horas` (não recoleta antes disso), `--intervalo-s` (espaço entre requisições).

### API REST (JSON)

| Método e caminho | Função |
| --- | --- |
| `GET /api/produtos?nome=dorflex&limite=20` | busca por palavras (ignora acentos e ordem) |
| `GET /api/produtos/{sku}/historico` | mudanças de preço de um SKU |
| `GET /api/saude` | situação do serviço e totais |
| `GET /api/vivo` | o processo está de pé (usado pelo healthcheck; nunca simulado) |
| `GET` e `PUT /api/admin/falhas` | consulta e configura a falha simulada |
| `POST /api/admin/coletar` | antecipa um ciclo de coleta |

A documentação interativa fica em `/docs` (ex.: <http://127.0.0.1:9200/docs>).

Formato das respostas e simulação de falhas: [README principal](../../README.md#serviços-de-farmácia-em-rest).

## Boa conduta na coleta

- Só acessa sitemaps e páginas de produto (`/<slug>/p`). A busca (`/busca`, `?_q=`,
  `map=`) é proibida pelo robots.txt do site e **nunca** é consultada.
- O robots.txt é lido e respeitado; o User-Agent identifica o projeto.
- Padrão de 1 requisição por segundo, com recuo exponencial e `Retry-After`.
- Resposta **403** ou **429 persistente** encerra o ciclo (`abortado` no resumo).
  Não há tentativa de contornar bloqueios.
- Este é um trabalho acadêmico: mantenha volumes pequenos e verifique os termos de uso
  do site antes de qualquer uso além disso.

## Testes

```bash
uv run pytest pipelines/paguemenos -q
```

Os testes usam um `Fetcher` falso e páginas de exemplo: não acessam a rede.

## Limitações conhecidas

- Preço **por loja/CEP** não é coletado (não verifiquei se o preço do JSON-LD varia por região).
- O sitemap marca todos os produtos com a data do dia (`lastmod` não é informativo),
  por isso a recoleta é controlada por `--ttl-horas`.
- A busca do servidor é `LIKE` (sem acento/relevância); para algo melhor, usar FTS5
  como em `src/sd_tema5/banco.py`.
