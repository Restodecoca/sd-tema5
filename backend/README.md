# Backend do comparador (Trabalho 2)

API REST/JSON em FastAPI entre o frontend e os quatro serviços de farmácia.

```
frontend ──HTTP/JSON──> backend :8000 ──HTTP/JSON──> paguemenos       :9200
                                      ├────────────> extrafarma       :9201
                                      ├────────────> drogariaspacheco :9202
                                      └────────────> venancio         :9203
```

```bash
uv run python -m backend servir                       # serviços em 127.0.0.1:9200-9203
uv run python -m backend servir \
  --servico paguemenos=http://10.0.0.2:9200 \
  --servico venancio=http://10.0.0.3:9203             # serviços em outras máquinas
```

A documentação interativa fica em `http://127.0.0.1:8000/docs`.

## Endpoints

| Método e caminho | O que faz |
| --- | --- |
| `GET /api/busca?nome=&limite=30` | consulta as farmácias e devolve os produtos consolidados |
| `GET /api/servicos` | política em uso, circuito e disponibilidade de cada farmácia |
| `GET /api/registros?limite=100&servico=&apenas_falhas=false` | consultas, tentativas e mudanças do circuito; `fonte` diz se veio do `postgres` ou da `memoria` |
| `GET /api/saude` | o backend responde e, em `banco`, se o Postgres está acessível (sempre 200) |
| `GET /api/servicos/{id}/falhas` | falha simulada ativa no serviço |
| `PUT /api/servicos/{id}/falhas` | ativa ou desativa uma falha no serviço |
| `GET /api/vivo` | o backend está de pé |

Erros do próprio backend: `{"status": "erro", "erro": "..."}` com 401, 403, 404, 422, 500
ou 502 (serviço não respondeu a um pedido de administração).

Os endpoints de falhas exigem o cabeçalho `X-Admin-Token` igual a `ADMIN_TOKEN`. Sem
`ADMIN_TOKEN`, só aceitam pedidos da própria máquina. Backend e serviços usam o mesmo valor.

## Resposta da busca

Exemplo ilustrativo, com a Venancio sem responder:

```json
{
  "status": "parcial",
  "consulta": "dorflex 36",
  "requisicao": "9f2c1a7b4e10",
  "tempo_ms": 6606.1,
  "servicos": [
    {"servico": "drogariaspacheco", "farmacia": "Drogarias Pacheco", "status": "sucesso",
     "situacao": "sucesso", "erro": null, "tempo_ms": 5.0, "tentativas": 1,
     "circuito": "fechado", "total": 1},
    {"servico": "venancio", "farmacia": "Drogaria Venancio", "status": "erro",
     "situacao": "timeout", "erro": "sem resposta em 2 s", "tempo_ms": 6605.0,
     "tentativas": 3, "circuito": "fechado", "total": 0}
  ],
  "total": 1,
  "produtos": [
    {"gtin": "7891058017507", "nome": "Dorflex 36 Comprimidos", "marca": "Dorflex",
     "imagem": "https://...", "menor_preco": 19.95, "economia": 0.0,
     "ofertas": [
       {"servico": "drogariaspacheco", "farmacia": "Drogarias Pacheco", "sku": "123",
        "nome": "Dorflex 36 Comprimidos", "preco": 19.95, "disponivel": true,
        "url": "https://...", "coletado_em": "2026-12-10T12:00:00+00:00"}
     ]}
  ]
}
```

| `status` | Quando | HTTP |
| --- | --- | --- |
| `completo` | todas as farmácias responderam | 200 |
| `parcial` | ao menos uma falhou | 200 |
| `indisponivel` | todas falharam | 503 |

Consolidação: um produto por GTIN, com no máximo uma oferta por farmácia. Itens sem GTIN não
são agrupados. `menor_preco` e `economia` consideram só as ofertas disponíveis.

## Tolerância a falhas

| Mecanismo | Padrão | Opção / variável |
| --- | --- | --- |
| Timeout por tentativa | 2 s | `--timeout-s` / `TIMEOUT_S` |
| Tentativas por busca | 3 | `--tentativas` / `TENTATIVAS` |
| Intervalo entre tentativas | 0,2 s e depois 0,4 s | `--intervalo-s` / `INTERVALO_RETRY_S` |
| Falhas seguidas para abrir o circuito | 5 | `--limite-falhas` / `LIMITE_FALHAS` |
| Tempo com o circuito aberto | 15 s | `--tempo-aberto-s` / `TEMPO_ABERTO_S` |

**Timeout.** Os serviços respondem do próprio banco em milissegundos. 2 s deixam folga para a
rede entre máquinas sem prender o usuário. As farmácias são consultadas em paralelo, então uma
lenta não atrasa a consulta às outras, mas a resposta espera a mais lenta: no pior caso
3 × 2 s + 0,6 s = 6,6 s.

O cliente HTTP do backend aceita até 1.000 conexões simultâneas. Com o limite padrão da biblioteca (100), buscas simultâneas esperavam numa fila que contava dentro do timeout, e o backend culpava serviços saudáveis (achado do experimento 5).

**Retry.** Só para falhas que podem passar sozinhas:

| Situação | Nova tentativa | Conta para o circuito |
| --- | --- | --- |
| `timeout`, `erro_conexao`, `erro_http` (5xx, 429 ou 4xx do proxy) | sim | sim |
| `resposta_invalida` (corpo fora do formato) | não | sim |
| `recusada` (4xx do próprio serviço) | não | não |

**Circuit Breaker.** Um por farmácia, contando cada chamada HTTP. Com 3 tentativas por busca,
ele abre durante a segunda busca seguida a um serviço fora do ar. Aberto, a busca nem chama o
serviço (`circuito_aberto`) e responde na hora com o resultado das outras.

```mermaid
stateDiagram-v2
    [*] --> Fechado
    Fechado --> Aberto: 5 falhas seguidas
    Aberto --> MeioAberto: passados 15 s, na próxima busca
    MeioAberto --> Fechado: chamada de teste com sucesso
    MeioAberto --> Aberto: chamada de teste com falha
```

**Registro.** Cada consulta a cada farmácia vira uma linha JSON em `dados/backend/registro.jsonl`
(`--registro` / `REGISTRO`), com data e hora, termo, situação, tempo total, cada tentativa com seu
tempo e erro, e o estado do circuito. As mudanças do circuito também são registradas. Os totais
de `/api/servicos` e a lista de `/api/registros` ficam em memória e zeram ao reiniciar; o arquivo
permanece.

## Registro no Postgres

Com `DATABASE_URL` (ou `--database-url`), cada consulta e cada mudança do circuito também vai
para a tabela `eventos` do schema `backend` (`BANCO_SCHEMA`), criada sozinha na primeira conexão.
O histórico sobrevive a reinícios e a redeploys.

```bash
DATABASE_URL=postgresql://usuario:senha@host:5432/banco uv run python -m backend servir
```

O banco é um extra, não uma dependência da busca:

- A gravação é feita em segundo plano, em lotes, a partir de uma fila. Uma busca nunca espera pelo banco.
- Se o Postgres cair, as buscas continuam e a fila guarda os eventos (até 10.000; passando disso
  descarta os mais antigos e conta em `perdidos`). Ao voltar, tudo é gravado em ordem, sem duplicar.
- Com o banco fora, `/api/registros` mostra só a memória (`fonte: "memoria"` e um `aviso`) e
  `/api/saude` informa `banco.ok: false`, `pendentes` e `perdidos`. O backend sobe mesmo sem o banco.
- Eventos com mais de `RETENCAO_DIAS` (padrão 30) são apagados a cada 6 horas.
- Os totais de `/api/servicos` continuam valendo desde que o backend subiu (`desde`).

Exemplo de análise do histórico (disponibilidade e tempo por farmácia nas últimas 24 h):

```sql
SELECT servico,
       count(*) AS consultas,
       round(100.0 * count(*) FILTER (WHERE situacao = 'sucesso') / count(*), 1) AS disponibilidade_pct,
       round(avg(tempo_ms)::numeric, 1) AS tempo_medio_ms
FROM backend.eventos
WHERE tipo = 'consulta' AND momento > now() - interval '24 hours'
GROUP BY servico ORDER BY servico;
```

## Demonstração das falhas

Com os serviços e o backend rodando:

```bash
falha() { curl -X PUT -H 'Content-Type: application/json' -d "$2" \
  "http://127.0.0.1:8000/api/servicos/$1/falhas"; echo; }

falha venancio '{"modo":"atraso","atraso_ms":800}'    # latência: busca completa, mais lenta
falha venancio '{"modo":"atraso","atraso_ms":5000}'   # timeout: resultado parcial, circuito abre
falha extrafarma '{"modo":"intermitente","falhas":2}' # o retry resolve na 3ª tentativa
falha paguemenos '{"modo":"indisponivel","duracao_s":30}'   # volta sozinha em 30 s
falha venancio '{"modo":"normal"}'                    # recuperação (circuito fecha em até 15 s)
```

Parar o processo ou o container de uma farmácia demonstra a indisponibilidade real
(`erro_conexao`).
