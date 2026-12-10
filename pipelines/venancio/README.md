# Pipeline Drogaria Venancio

Pipeline de dados que monitora os preços do site <https://www.drogariavenancio.com.br/>
(plataforma VTEX). Usa a base comum em [`../vtex/`](../vtex/) com o extrator padrão
(JSON-LD); esta pasta contém só o domínio, a porta e os testes.

## Uso

Na raiz do repositório:

```bash
# um ciclo e sai (50 produtos, 1 requisição por segundo)
uv run python -m pipelines.venancio coletar --limite 50

# servidor: ciclo imediato e depois a cada 6 h; consultas na porta 9203
uv run python -m pipelines.venancio servir

# em outro terminal
uv run python -m pipelines.venancio consultar --termo dipirona
```

As demais opções, o protocolo do servidor e as regras de boa conduta são os mesmos do
[pipeline da Pague Menos](../paguemenos/README.md).

## Testes

```bash
uv run pytest pipelines/venancio -q
```

## Observações

- A página traz o código de barras (EAN) no campo `gtin`, útil para comparar o mesmo
  produto entre farmácias.
- Preço **por loja/CEP** não é coletado.
- Antes de usar além deste trabalho acadêmico, confira os termos de uso do site.
