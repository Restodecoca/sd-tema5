# Modelagem — Agregador de Preços de Farmácias

**Tema 5 — Sistemas Distribuídos**  
Os diagramas de arquitetura, sequência, implantação e dados usam Mermaid,
renderizável no GitHub, VS Code e na maioria dos visualizadores Markdown; o
diagrama de casos de uso é uma imagem PNG gerada por script.

## 1. Diagrama de casos de uso

Diagrama UML em notação padrão (atores, fronteira do sistema, elipses,
associações e relações `«include»`/`«extend»`), gerado por
`uv run python scripts/gerar_diagramas.py`, pois o Mermaid não possui diagrama
de casos de uso.

![Diagrama de casos de uso UML](diagramas/casos-de-uso.png)

**Atores:** *Usuário* e *Apresentador/Administrador* iniciam casos de uso; o
*Serviço de Farmácia* é um ator secundário (sistema externo consultado pelo
agregador). O agregador faz parte do sistema, não é um ator.

**Relações:**

- UC02 `«include»` UC01: comparar uma cesta executa a consulta de preço para cada
  item e depois calcula o ranking.
- UC03 e UC04 `«extend»` UC01: variações opcionais do modo de execução.
- UC05 e UC06 `«extend»` UC01: tratamento de falha e de timeout, acionados apenas
  quando uma fonte está indisponível ou lenta.
- UC07 e UC08 apoiam a avaliação e a apresentação.

## 2. Diagrama de componentes (arquitetura)

```mermaid
flowchart TB
    subgraph Cliente["Cliente"]
        CLI["CLI (cliente.py)"]
        WEB["Streamlit opcional (web/app.py)"]
    end

    subgraph Agregador["Agregador (processo)"]
        SRV["Servidor TCP multithread"]
        EXEC["ThreadPoolExecutor"]
        POOL["Pool de conexões por fonte"]
        CONSOL["Consolidação / ranking"]
    end

    subgraph FA["Farmácia A"]
        FA_SRV["Servidor TCP"]
        FA_DB[("SQLite A")]
    end
    subgraph FB["Farmácia B"]
        FB_SRV["Servidor TCP"]
        FB_DB[("SQLite B")]
    end
    subgraph FC["Farmácia C"]
        FC_SRV["Servidor TCP"]
        FC_DB[("SQLite C")]
    end
    subgraph FD["Farmácia D"]
        FD_SRV["Servidor TCP"]
        FD_DB[("SQLite D")]
    end

    CLI -- "TCP/JSON" --> SRV
    WEB -- "TCP/JSON" --> SRV
    SRV --> EXEC
    EXEC --> POOL
    POOL -- "TCP/JSON" --> FA_SRV
    POOL -- "TCP/JSON" --> FB_SRV
    POOL -- "TCP/JSON" --> FC_SRV
    POOL -- "TCP/JSON" --> FD_SRV
    FA_SRV --> FA_DB
    FB_SRV --> FB_DB
    FC_SRV --> FC_DB
    FD_SRV --> FD_DB
    EXEC --> CONSOL
```

**Correspondência com o código:**

| Componente | Módulo/classe |
| --- | --- |
| Servidor do agregador | `ServicoAgregador`, `ServidorAgregador`, `HandlerAgregador` |
| Executor concorrente | `ThreadPoolExecutor` criado em `ServicoAgregador` |
| Pool de conexões | `PoolConexoes` |
| Consolidação/ranking | `ServicoAgregador.consultar`, `_ranking`, `_melhor_por_item` |
| Servidor de farmácia | `ServicoFarmacia`, `ServidorFarmacia`, `HandlerFarmacia` |
| Persistência | `BancoFarmacia` (SQLite + FTS5) |
| Protocolo | `Conexao`, `codificar`, `decodificar` |
| Validação | modelos Pydantic em `mensagens.py` |

## 3. Diagrama de sequência — consulta concorrente

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant C as Cliente
    participant A as Agregador
    participant E as Executor
    participant F1 as Farmácia A
    participant F2 as Farmácia B
    participant F3 as Farmácia C
    participant F4 as Farmácia D
    participant DB as SQLite (cada farmácia)

    U->>C: informa produto "dipirona"
    C->>A: {"op":"consultar","produto":"dipirona","modo":"concorrente"}
    A->>A: valida mensagem (Pydantic)
    A->>E: submete 4 tarefas
    par Em paralelo
        E->>F1: buscar dipirona
        F1->>DB: SELECT ... MATCH 'dipirona*'
        DB-->>F1: produtos/preços
        F1-->>E: {"status":"ok", resultados, tempo_ms}
    and
        E->>F2: buscar dipirona
        F2->>DB: SELECT ...
        DB-->>F2: produtos/preços
        F2-->>E: resposta
    and
        E->>F3: buscar dipirona
        F3->>DB: SELECT ...
        DB-->>F3: produtos/preços
        F3-->>E: resposta
    and
        E->>F4: buscar dipirona
        F4->>DB: SELECT ...
        DB-->>F4: produtos/preços
        F4-->>E: resposta
    end
    E-->>A: resultados + tempos por fonte
    A->>A: consolida, ordena e identifica menor preço
    A-->>C: {"status":"ok", resultados, melhor, tempos, falhas}
    C-->>U: tabela, menor preço e tempos
```

## 4. Diagrama de sequência — fonte indisponível/timeout

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente
    participant A as Agregador
    participant E as Executor
    participant F1 as Farmácia A
    participant F2 as Farmácia B
    participant F3 as Farmácia C
    participant F4 as Farmácia D (lenta/desligada)

    C->>A: consultar dipirona (timeout 200 ms)
    A->>E: submete 4 tarefas
    E->>F1: buscar
    F1-->>E: ok (rápida)
    E->>F2: buscar
    F2-->>E: ok
    E->>F3: buscar
    F3-->>E: ok
    E->>F4: buscar
    alt timeout de socket
        F4--xE: sem resposta em 200 ms
        E-->>A: falha tipo "timeout"
    else conexão recusada
        E-->>A: falha tipo "conexao"
    end
    E-->>A: 3 resultados + 1 falha
    A->>A: consolida fontes saudáveis
    A-->>C: {"status":"ok", resultados, falhas:[...]}
    C-->>C: exibe resultados parciais e aviso de falha
```

## 5. Diagrama de implantação (processos)

```mermaid
flowchart LR
    subgraph Host["Máquina local (127.0.0.1)"]
        P1["Processo farmácia A<br/>porta 9101<br/>SQLite A"]
        P2["Processo farmácia B<br/>porta 9102<br/>SQLite B"]
        P3["Processo farmácia C<br/>porta 9103<br/>SQLite C"]
        P4["Processo farmácia D<br/>porta 9104<br/>SQLite D"]
        PA["Processo agregador<br/>porta 9000"]
        PC["Processo cliente<br/>CLI ou Streamlit"]
    end
    PC -- "TCP" --> PA
    PA -- "TCP" --> P1
    PA -- "TCP" --> P2
    PA -- "TCP" --> P3
    PA -- "TCP" --> P4
```

Cada farmácia é um processo separado (`sd-tema5 farmacia`), o agregador é outro
(`sd-tema5 agregador`) e o cliente é um terceiro (`sd-tema5 cliente` ou
`streamlit run web/app.py`). As portas são configuráveis; a demonstração imprime a porta efetiva do
agregador (normalmente 9106) e usa 9101–9104 para as farmácias.

## 6. Modelo de dados (SQLite por farmácia)

```mermaid
erDiagram
    PRODUTOS {
        integer id PK
        text nome
        text nome_normalizado
        text categoria
        integer preco_centavos
        integer estoque
    }
    PRODUTOS_FTS {
        text nome_normalizado
    }
    META {
        text chave PK
        text valor
    }
    PRODUTOS ||--|| PRODUTOS_FTS : "indice FTS5 (rowid)"
```

- `produtos`: dados exibidos ao usuário; preço em centavos para evitar erro de
  ponto flutuante.
- `produtos_fts`: tabela virtual FTS5 (conteúdo externo) para busca por prefixo.
- `meta`: versão do esquema, nome da farmácia e quantidade de produtos.
- Índice `idx_produtos_preco` apoia a ordenação/contagem por preço.

## 7. Máquina de estados simplificada do servidor de farmácia

```mermaid
stateDiagram-v2
    [*] --> Ocioso
    Ocioso --> Atendendo: conexão TCP aceita
    Atendendo --> Lendo: recebe mensagem
    Lendo --> Validando: JSON válido
    Validando --> Consultando: requisição válida
    Consultando --> Respondendo: consulta SQLite concluída
    Respondendo --> Lendo: conexão mantida
    Lendo --> ErroProtocolo: JSON inválido / conexão encerrada
    ErroProtocolo --> [*]: responde erro e fecha
    Respondendo --> [*]: cliente desconecta
```
