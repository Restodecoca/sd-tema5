# Protocolo de Aplicação

**Projeto:** Agregador de Preços de Farmácias — Tema 5  
**Transporte:** TCP  
**Formato:** JSON UTF-8, uma mensagem por linha (`\n`)  
**Versão:** 1

## 1. Visão geral

Existem dois enlaces de aplicação:

1. **Cliente → Agregador**: o cliente solicita uma consulta, comparação,
   verificação de disponibilidade ou estatísticas.
2. **Agregador → Farmácia**: o agregador solicita a busca de um produto em uma
   farmácia.

Cada conexão TCP pode transportar **várias mensagens** (keep-alive). O cliente
e o pool de conexões do agregador reutilizam a conexão para reduzir o custo de
handshake. O fim de uma mensagem é indicado pelo caractere de nova linha; o
JSON pode conter acentos e textos com espaços normalmente.

```text
+--------+    {"op":"consultar",...}\n     +-----------+    {"op":"buscar",...}\n    +-----------+
|Cliente | ------------------------------> | Agregador | --------------------------> | Farmácia  |
|        | <------------------------------ |           | <-------------------------- | (SQLite)  |
+--------+    {"status":"ok",...}\n        +-----------+    {"status":"ok",...}\n     +-----------+
```

## 2. Enquadramento e limites

- Codificação: UTF-8.
- Delimitador: `\n` (LF). Não é permitido JSON formatado em várias linhas.
- Tamanho máximo de uma mensagem: **1 MiB** (1.048.576 bytes).
- Uma mensagem deve ser um **objeto JSON** (não array, não escalar).
- Campos desconhecidos são rejeitados (`extra="forbid"` no Pydantic).
- Timeout de leitura do cliente e do agregador: configurável por requisição;
  padrão de 2 s por fonte no agregador.
- Uma conexão pode permanecer aberta após uma resposta de erro de validação;
  erros de enquadramento/JSON inválido encerram a conexão.

## 3. Protocolo Cliente ↔ Agregador

### 3.1 Requisição `consultar`

```json
{
  "op": "consultar",
  "produto": "dipirona",
  "modo": "concorrente",
  "timeout_s": 2.0
}
```

| Campo | Tipo | Obrigatório | Regra |
| --- | --- | --- | --- |
| `op` | string | sim | `"consultar"` |
| `produto` | string | sim | 1–200 caracteres, sem espaços nas bordas |
| `modo` | string | não | `"concorrente"` (padrão) ou `"sequencial"` |
| `timeout_s` | número | não | 0,05–30,0; padrão 2,0 |
| `ordenar` | string | não | `"preco"` (padrão, menor primeiro), `"nome"` (A–Z) ou `"estoque"` (maior primeiro) |
| `categoria` | string | não | filtra por categoria (`medicamentos`, `saude`, `higiene`); ignora caixa e acentos |
| `somente_estoque` | booleano | não | `true` descarta produtos sem unidades em estoque; padrão `false` |

Exemplo com ordenação e filtros:

```json
{"op": "consultar", "produto": "protetor", "ordenar": "estoque",
 "categoria": "higiene", "somente_estoque": true}
```

> O valor padrão do agregador é 2 s. Nos experimentos de indisponibilidade, o
> cliente envia `timeout_s: 0.2` para provocar o timeout de forma controlada;
> o campo é uma configuração por requisição, não uma mudança de protocolo.

### 3.2 Requisição `comparar`

```json
{
  "op": "comparar",
  "produtos": ["dipirona", "paracetamol", "protetor", "escova"],
  "modo": "concorrente",
  "timeout_s": 2.0
}
```

`produtos` aceita de 1 a 10 itens; cada item segue a mesma regra de `produto`.

Campos opcionais, além de `modo` e `timeout_s`:

| Campo | Tipo | Regra |
| --- | --- | --- |
| `quantidades` | lista de inteiros | 1–999 cada; mesmo tamanho de `produtos` (senão `requisicao_invalida`); padrão 1 de cada |
| `categoria`, `somente_estoque`, `ordenar` | | iguais aos de `consultar` |

Com `"quantidades": [3, 2]` para `["dipirona", "soro"]`, o `total_centavos` de cada fonte
soma `preço × quantidade` (3 dipironas e 2 soros).

### 3.3 Requisição `ping`

```json
{"op": "ping"}
```

Resposta:

```json
{
  "status": "ok",
  "op": "ping",
  "servico": "agregador",
  "horario": "2026-11-09T20:00:00+00:00",
  "fontes": 4
}
```

### 3.4 Requisição `stats`

```json
{"op": "stats"}
```

Resposta (exemplo):

```json
{
  "status": "ok",
  "op": "stats",
  "uptime_s": 12.3,
  "consultas": 2,
  "comparacoes": 1,
  "falhas": 0,
  "modo_sequencial": 1,
  "modo_concorrente": 1,
  "pool_criacoes": 4,
  "pool_reusos": 8,
  "usar_pool": true,
  "max_workers": 64,
  "fontes": ["Farmácia Saúde", "Drogaria Popular", "Farmácia Central", "Drogaria Bem-Estar"]
}
```

### 3.5 Resposta de consulta/comparação

```json
{
  "status": "ok",
  "op": "consultar",
  "modo": "concorrente",
  "produtos": ["dipirona"],
  "resultados": [
    {
      "fonte": "Farmácia Saúde",
      "consulta": "dipirona",
      "nome": "Dipirona Monoidratada 500mg 20cp",
      "categoria": "medicamentos",
      "preco_centavos": 430,
      "estoque": 35
    }
  ],
  "melhor": {
    "fonte": "Farmácia Saúde",
    "consulta": "dipirona",
    "nome": "Dipirona Monoidratada 500mg 20cp",
    "categoria": "medicamentos",
    "preco_centavos": 430,
    "estoque": 35
  },
  "por_fonte": [
    {
      "fonte": "Farmácia Saúde",
      "ok": true,
      "tempo_ms": 42.1,
      "itens": [
        {
          "consulta": "dipirona",
          "nome": "Dipirona Monoidratada 500mg 20cp",
          "preco_centavos": 430,
          "quantidade": 1
        }
      ]
    }
  ],
  "falhas": [],
  "tempos": {
    "total_ms": 45.8,
    "por_fonte": {"Farmácia Saúde": 42.1},
    "sequencial_equivalente_ms": 178.6
  },
  "ranking": null,
  "melhor_por_item": null
}
```

Em `comparar`, `ranking` e `melhor_por_item` são preenchidos:

```json
{
  "ranking": [
    {
      "fonte": "Drogaria Popular",
      "total_centavos": 5810,
      "completo": true,
      "itens_faltantes": []
    }
  ],
  "melhor_por_item": [
    {
      "consulta": "protetor",
      "fonte": "Farmácia Saúde",
      "nome": "Protetor Solar FPS 50 200ml",
      "preco_centavos": 3710,
      "quantidade": 1
    }
  ]
}
```

**Semântica dos campos principais:**

- `resultados`: todas as linhas encontradas, ordenadas pelo critério `ordenar`
  (padrão: `preco_centavos`).
- `melhor`: a linha de menor preço entre todas as fontes (ou `null`), qualquer que
  seja o critério de ordenação.
- `quantidade` (em `por_fonte.itens` e `melhor_por_item`): unidades pedidas do item (1 se
  `quantidades` for omitido); `preco_centavos` é sempre o preço unitário.
- `por_fonte.itens`: o menor preço de cada termo pesquisado naquela fonte.
- `falhas`: uma entrada por fonte que não respondeu; `tipo` é `conexao`,
  `timeout`, `protocolo` ou `servico`. No modo concorrente a consulta não passa de
  `timeout_s` (mais 0,1 s de folga): a fonte que não respondeu nesse prazo vira falha
  `timeout` e as demais são devolvidas (resposta parcial).
- `tempos.total_ms`: tempo de parede medido no agregador.
- `tempos.sequencial_equivalente_ms`: soma dos tempos individuais das fontes,
  útil para estimar o custo da estratégia sequencial.
- `ranking`: apenas em `comparar`; fontes incompletas aparecem com
  `completo: false` e a lista `itens_faltantes`.
- `melhor_por_item`: apenas em `comparar`; melhor fonte/preço para cada termo.

## 4. Protocolo Agregador ↔ Farmácia

### 4.1 Busca

```json
{"op": "buscar", "produto": "dipirona", "limite": 20}
```

| Campo | Tipo | Obrigatório | Regra |
| --- | --- | --- | --- |
| `op` | string | sim | `"buscar"` |
| `produto` | string | sim | 1–200 caracteres |
| `limite` | inteiro | não | 1–100; padrão 20 |
| `ordenar`, `categoria`, `somente_estoque` | | como em `consultar`; os filtros valem antes do `limite` |

Resposta:

```json
{
  "status": "ok",
  "op": "buscar",
  "fonte": "Farmácia Saúde",
  "produto": "dipirona",
  "resultados": [
    {
      "nome": "Dipirona Monoidratada 500mg 20cp",
      "categoria": "medicamentos",
      "preco_centavos": 430,
      "estoque": 35
    }
  ],
  "tempo_ms": 0.42
}
```

### 4.2 Ping e informações

```json
{"op": "ping"}
```

```json
{"op": "info"}
```

Respostas:

```json
{
  "status": "ok",
  "op": "ping",
  "fonte": "Farmácia Saúde",
  "horario": "2026-11-09T20:00:00+00:00"
}
```

```json
{
  "status": "ok",
  "op": "info",
  "fonte": "Farmácia Saúde",
  "produtos": 15,
  "latencia_ms": 0.0,
  "uptime_s": 10.5
}
```

## 5. Erros

Toda resposta de erro tem o formato:

```json
{
  "status": "erro",
  "codigo": "requisicao_invalida",
  "erro": "requisicao invalida: produto: String should have at least 1 character"
}
```

| Código | Quando ocorre | Ação do servidor |
| --- | --- | --- |
| `requisicao_invalida` | JSON válido, mas campo ausente/inválido | Responde erro e mantém a conexão |
| `protocolo` | JSON inválido, mensagem vazia ou acima de 1 MiB | Responde erro e encerra a conexão |
| `interno` | Falha inesperada no processamento | Responde erro e mantém o serviço no ar |

No agregador, falhas de fonte **não** são erros da requisição: a resposta é
`status: ok` e a fonte aparece em `falhas`, com o tipo correspondente.

## 6. Exemplo de sessão (cliente)

```bash
uv run sd-tema5 cliente --porta 9000 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9000 --produto dipirona --modo sequencial
uv run sd-tema5 cliente --porta 9000 --produtos dipirona paracetamol protetor escova
uv run sd-tema5 cliente --porta 9000 --stats
uv run sd-tema5 cliente --porta 9000 --produto dipirona --json
```

## 7. Decisões de projeto

- **JSON por linha** foi escolhido por simplicidade, legibilidade e facilidade
  de depuração com `nc`/`telnet`; o parser aceita mensagens fragmentadas e
  múltiplas mensagens no mesmo pacote.
- **Pydantic** valida a borda e produz objetos tipados; `extra="forbid"` evita
  erros silenciosos de digitação.
- **Timeout por fonte** permite que uma farmácia lenta não bloqueie a resposta.
- **Pool de conexões** mantém conexões TCP vivas entre consultas; conexões
  quebradas são descartadas e uma nova é tentada uma vez.
- **Protocolo versionado** por esta documentação; mudanças incompatíveis devem
  incrementar a versão.
