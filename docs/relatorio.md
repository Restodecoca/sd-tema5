# Relatório Técnico — Agregador de Preços de Farmácias

**Disciplina:** Sistemas Distribuídos  
**Professor:** Gleison de Oliveira Medeiros  
**Curso:** Sistemas de Informação — FACSI/UNIFESSPA  
**Tema:** 5 — Agregador de Preços de Farmácias  
**Grupo:** V — Gabriel Silva, Anthony, Luan, Daniel, Isaque  
**Data:** 16/11/2026

## Resumo

Este trabalho apresenta um agregador de preços de farmácias desenvolvido em
Python com comunicação real por sockets TCP e concorrência por threads. Quatro
farmácias independentes executam como processos separados, cada uma com seu
próprio banco SQLite. O agregador recebe consultas de múltiplos clientes,
executa as buscas de forma sequencial ou concorrente e consolida os resultados,
identificando o menor preço e o menor custo total de uma cesta. O sistema
também trata falhas e timeouts de fontes individuais, registra tempos e expõe
estatísticas de uso. Os experimentos mostram que, com latência artificial de
100 ms por fonte, a consulta concorrente é aproximadamente **3,94×** mais rápida
que a sequencial; com 200 ms, o ganho chega a **3,97×**. Uma fonte desligada ou
lenta não impede a resposta: o agregador devolve os resultados das fontes
saudáveis e registra a falha. O código é validado por **118 testes
automatizados**, `mypy` strict, `pyright` strict e Ruff.

## 1. Introdução

Plataformas de comparação de preços precisam consultar várias fontes
independentes e responder ao usuário em tempo útil. Quando as consultas são
feitas uma após a outra, o tempo total cresce com a soma das latências; quando
são feitas simultaneamente, o tempo se aproxima da fonte mais lenta. Esse é o
problema central do Tema 5: construir um **agregador de preços de farmácias**
que consulte pelo menos quatro serviços independentes, consolide os resultados
e permita comparar as estratégias sequencial e concorrente.

O trabalho integra conceitos de Sistemas Distribuídos e Redes de Computadores
(sockets TCP, processos, threads, concorrência, tolerância a falhas) com
Engenharia de Software (levantamento de requisitos, modelagem UML, testes,
documentação e análise experimental).

### 1.1 Objetivos

- Desenvolver uma aplicação cliente-servidor com sockets TCP reais.
- Consultar quatro farmácias independentes, cada uma com banco SQLite próprio.
- Comparar consultas sequenciais e concorrentes com threads.
- Consolidar preços, ordenar e identificar a melhor opção.
- Tratar indisponibilidade, lentidão e mensagens inválidas.
- Registrar tempos e gerar tabelas e gráficos dos experimentos.
- Documentar requisitos, protocolo, arquitetura, resultados e apresentação.

### 1.2 Escopo

O catálogo é simulado e inclui produtos de alimentos, higiene, medicamentos e
saúde. Não há integração com farmácias reais, pagamento ou autenticação. O
frontend Streamlit é um extra de demonstração; a interface principal é a CLI.
O documento completo de requisitos está em [`requisitos.md`](requisitos.md).

## 2. Requisitos e modelagem

### 2.1 Requisitos funcionais essenciais

| Código | Requisito |
| --- | --- |
| RF01 | Pesquisar produtos farmacêuticos e de higiene por nome |
| RF02 | Consultar pelo menos quatro farmácias independentes |
| RF03 | Executar consultas sequenciais |
| RF04 | Executar consultas concorrentes com threads |
| RF05 | Consolidar os resultados em uma resposta única |
| RF06 | Ordenar os resultados pelo menor preço |
| RF07 | Identificar o menor preço e a farmácia vencedora |
| RF08 | Comparar uma cesta e calcular o custo total por farmácia |
| RF09 | Identificar a melhor opção por item |
| RF10 | Registrar tempos por fonte e total |
| RF11 | Atender múltiplos clientes simultaneamente |
| RF12 | Tratar fonte indisponível sem abortar a consulta |
| RF13 | Aplicar timeout por fonte |
| RF14 | Validar mensagens e responder erros padronizados |
| RF15 | Expor estatísticas de uso e do pool |
| RF16 | Oferecer demonstração com processos independentes |

Os requisitos não funcionais incluem sockets TCP reais, concorrência com
threads, atendimento de múltiplas conexões, tolerância a falhas, experimentos
reproduzíveis, tipagem estática e bancos leves. A rastreabilidade completa
(requisito → módulo → teste) está em [`requisitos.md`](requisitos.md).

### 2.2 Casos de uso

Os casos de uso principais são: consultar preço de um produto, comparar uma
cesta, consultar nos modos sequencial e concorrente, tratar fonte
indisponível/lenta, consultar estatísticas e demonstrar o sistema. O diagrama
de casos de uso, os diagramas de componentes, sequência, implantação e o modelo
de dados estão em [`modelagem.md`](modelagem.md). As figuras abaixo resumem a
arquitetura e o fluxo principal no próprio relatório.

```mermaid
flowchart LR
    C[Cliente CLI/Streamlit] -->|TCP/JSON| A[Agregador multithread]
    A -->|TCP/JSON| F1[Farmácia A + SQLite]
    A -->|TCP/JSON| F2[Farmácia B + SQLite]
    A -->|TCP/JSON| F3[Farmácia C + SQLite]
    A -->|TCP/JSON| F4[Farmácia D + SQLite]
```

```mermaid
sequenceDiagram
    actor U as Usuário
    participant C as Cliente
    participant A as Agregador
    participant F as 4 Farmácias
    U->>C: produto e modo
    C->>A: consultar (JSON)
    A->>A: valida com Pydantic
    par Consultas simultâneas
        A->>F: buscar produto
        F-->>A: preços + tempo
    end
    A->>A: ordena, consolida e identifica o menor
    A-->>C: resultados + tempos + falhas
    C-->>U: tabela e menor preço
```

### 2.3 Modelo de dados resumido

Cada farmácia possui `produtos` (nome, categoria, preço em centavos, estoque),
uma tabela virtual FTS5 `produtos_fts` para busca textual e `meta` com nome e
versão do esquema. O banco é criado por `dados.gerar_bancos` e aberto em modo
somente leitura pelos serviços. O detalhamento está em
[`modelagem.md`](modelagem.md).

## 3. Arquitetura e implementação

### 3.1 Visão geral

```text
Cliente (CLI/Streamlit)
        │ TCP/JSON
        ▼
Agregador (processo, porta 9000)
  ├─ servidor TCP multithread (um handler por cliente)
  ├─ ThreadPoolExecutor compartilhado
  ├─ pool de conexões persistentes por farmácia
  └─ consolidação, ranking, timeout e falhas
        │ TCP/JSON
        ▼
Farmácias A, B, C e D (processos, portas 9101..9104)
  └─ servidor TCP multithread + SQLite (FTS5)
```

O projeto é modular:

| Módulo | Papel |
| --- | --- |
| `protocolo.py` | Enquadramento JSON por linha, `Conexao` TCP, timeouts, erros |
| `mensagens.py` | Modelos Pydantic de requisição e resposta |
| `banco.py` | Repositório SQLite, busca FTS5, modo somente leitura, `EXPLAIN` |
| `dados.py` | Catálogo determinístico e geração dos quatro bancos |
| `farmacia.py` | Serviço TCP de uma farmácia, latência artificial e multithread |
| `agregador.py` | Serviço TCP do agregador, pool, executor e consolidação |
| `cliente.py` | Cliente persistente e formatação dos resultados |
| `estatistica.py` | Média, mediana, desvio, P95 e tabelas Markdown |
| `experimentos.py` | Execução dos cinco experimentos obrigatórios |
| `graficos.py` | Gráficos Matplotlib |
| `demo.py` | Orquestração de processos independentes |
| `cli.py` | Subcomandos e interface de linha de comando |

### 3.2 Protocolo de aplicação

A comunicação usa **JSON UTF-8 delimitado por nova linha**. Cada conexão pode
transportar várias mensagens (keep-alive), o que reduz o custo de handshake. O
tamanho máximo de mensagem é 1 MiB. As mensagens são validadas com Pydantic,
que rejeita campos desconhecidos e aplica limites de tamanho.

Exemplo de requisição do cliente:

```json
{"op":"consultar","produto":"dipirona","modo":"concorrente","timeout_s":2.0}
```

Exemplo de resposta consolidada (resumida):

```json
{
  "status": "ok",
  "op": "consultar",
  "modo": "concorrente",
  "produtos": ["dipirona"],
  "resultados": [
    {"fonte":"Farmácia Saúde","consulta":"dipirona","nome":"Dipirona Monoidratada 500mg 20cp","categoria":"medicamentos","preco_centavos":490,"estoque":40}
  ],
  "melhor": {"fonte":"Farmácia Saúde","preco_centavos":490},
  "falhas": [],
  "tempos": {"total_ms": 45.8, "por_fonte": {"Farmácia Saúde": 42.1}, "sequencial_equivalente_ms": 178.6}
}
```

A documentação completa, com todas as operações e códigos de erro, está em
[`protocolo.md`](protocolo.md).

### 3.3 Persistência SQLite

Cada farmácia tem um banco próprio. O esquema contém:

- `produtos`: nome, nome normalizado, categoria, preço em centavos e estoque.
- `produtos_fts`: tabela virtual FTS5 com tokenizador `unicode61` e remoção de
  diacríticos, usada para busca por prefixo.
- `meta`: versão do esquema, nome da farmácia e quantidade de produtos.

A semeadura usa `journal_mode=WAL` e `synchronous=NORMAL`. As conexões de leitura
usam `mode=ro`, `query_only`, `mmap_size`, cache de 16 MB e `temp_store=MEMORY`.
O preço é armazenado em centavos para evitar arredondamento de ponto flutuante.

A revisão dos planos de consulta com `EXPLAIN QUERY PLAN` confirma o uso dos
índices:

```text
=== busca_fts ===
  SCAN produtos_fts VIRTUAL TABLE INDEX 0:M1
  SEARCH p USING INTEGER PRIMARY KEY (rowid=?)
  USE TEMP B-TREE FOR ORDER BY

=== contagem ===
  SCAN produtos USING COVERING INDEX idx_produtos_preco

=== nome_farmacia ===
  SEARCH meta USING INDEX sqlite_autoindex_meta_1 (chave=?)
```

O `EXPLAIN` é usado como revisão de desempenho nos testes, não como
funcionalidade exposta ao usuário final.

### 3.4 Concorrência

O agregador mantém:

- um `ThreadingTCPServer` com uma thread por cliente conectado;
- um `ThreadPoolExecutor` compartilhado para as consultas às fontes;
- um pool LIFO de conexões TCP por farmácia;
- um contador de consultas, modos e falhas protegido por lock.

No modo concorrente, uma tarefa por farmácia é submetida ao executor e o
agregador espera todas terminarem. No modo sequencial, as fontes são consultadas
em ordem. O pool evita abrir uma conexão TCP nova a cada consulta; se uma
conexão estiver quebrada, ela é descartada e uma nova é tentada uma vez. O
timeout é aplicado no socket de cada fonte, de modo que uma farmácia lenta não
bloqueie as demais.

A consolidação:

1. coleta todas as linhas de todas as fontes;
2. ordena por `preco_centavos`, nome e fonte;
3. define `melhor` como a primeira linha;
4. em uma cesta, calcula o menor preço de cada termo por fonte, soma os totais,
   ordena o ranking e destaca fontes incompletas.

### 3.5 Tratamento de erros

- JSON inválido ou mensagem acima de 1 MiB: resposta de erro `protocolo` e
  fechamento da conexão.
- Campo inválido/ausente: resposta `requisicao_invalida` e conexão mantida.
- Fonte desligada: falha `conexao`, resultados parciais.
- Fonte lenta: falha `timeout`, resultados parciais.
- Resposta inválida de uma fonte: falha `protocolo`.
- Erro inesperado na fonte: falha `servico`, sem derrubar o agregador.
- Erro interno no agregador: resposta `interno`, serviço continua.

O encerramento do servidor de farmácia fecha conexões keep-alive ativas e espera
os handlers terminarem antes de fechar o banco, evitando erros durante o
shutdown.

### 3.6 Interface e demonstração

A CLI oferece:

```bash
uv run sd-tema5 farmacia --identificador a --porta 9101
uv run sd-tema5 agregador --porta 9000
uv run sd-tema5 cliente --porta 9000 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9000 --produtos arroz feijao leite dipirona
uv run sd-tema5 cliente --porta 9000 --stats
```

O comando `sd-tema5 demo` sobe quatro farmácias e o agregador como processos
independentes, executa consultas de exemplo e imprime tabelas, tempos e
estatísticas. O frontend opcional em Streamlit (`web/app.py`) consome o mesmo
protocolo TCP e serve para uma apresentação visual.

### 3.7 Qualidade e testes

- 118 testes automatizados cobrem protocolo, banco, dados, farmácia,
  agregador, cliente, CLI e estatística.
- `mypy` strict: sem erros.
- `pyright` strict: sem erros.
- `ruff` com regras de estilo e docstrings públicas: sem erros.
- Testes de integração usam sockets TCP reais em portas efêmeras.

## 4. Experimentos e resultados

### 4.1 Metodologia

Os experimentos controlados rodam as quatro farmácias e o agregador como
serviços independentes no mesmo processo de teste, em portas efêmeras, para
permitir ajustar a latência artificial de cada farmácia em tempo real. A
comunicação continua sendo TCP real. A demonstração prática usa processos
separados. Cada medição usa `tempos.total_ms` reportado pelo agregador (tempo de
parede no servidor), alternando a ordem dos modos para reduzir viés de
aquecimento. Não há cache de resultados entre requisições.

Ambiente: Python 3.12.14, Linux WSL2, 16 CPUs lógicas. Repetições: 15 para o
baseline; 7 para cada latência; 5 consultas por cliente no experimento de
múltiplos clientes. Os dados completos estão em
[`experimentos.md`](experimentos.md) e `resultados/experimentos.json`.

### 4.2 Experimentos 1 e 2 — sequencial vs concorrente sem latência

| Modo | n | Média (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 3,08 | 2,61 | 6,26 | 1,09 |
| Concorrente | 15 | 2,78 | 2,74 | 3,36 | 0,28 |

Sem latência artificial, os tempos são praticamente equivalentes: nesta
execução, 3,08 ms no sequencial e 2,78 ms no concorrente. A diferença é pequena
e varia com a carga do ambiente; o ganho consistente aparece quando as fontes
têm latência independente, como no experimento 3.

### 4.3 Experimento 3 — latência artificial

| Latência (ms) | Sequencial médio (ms) | Concorrente médio (ms) | Speedup |
| --- | --- | --- | --- |
| 0 | 8,12 | 5,21 | 1,56× |
| 25 | 105,02 | 27,89 | 3,77× |
| 50 | 204,23 | 52,56 | 3,89× |
| 100 | 403,99 | 102,44 | 3,94× |
| 200 | 803,80 | 202,61 | 3,97× |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

![Speedup por latência](../resultados/graficos/speedup_por_latencia.png)

O speedup se aproxima do limite teórico de 4× (quatro fontes), descontados
threads, JSON, agregação e overhead do sistema operacional. O tempo concorrente
cresce praticamente só com a latência de uma fonte, enquanto o sequencial cresce
com a soma das quatro.

### 4.4 Experimento 4 — múltiplos clientes

| Clientes | Consultas | Parede (s) | Vazão (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 0,27 | 18,7 | 53,29 | 53,74 | 0 |
| 2 | 10 | 0,27 | 36,9 | 53,60 | 60,44 | 0 |
| 4 | 20 | 0,30 | 66,4 | 58,18 | 83,68 | 0 |
| 8 | 40 | 0,40 | 100,0 | 70,89 | 145,93 | 0 |
| 16 | 80 | 0,57 | 141,0 | 100,78 | 233,71 | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

A vazão cresce de 18,7 para 141,0 consultas por segundo ao passar de 1 para 16
clientes, sem erros. A latência individual cresce com a contenção de CPU, mas o
sistema continua atendendo todos os clientes. O pool de conexões e o executor
compartilhado evitam criar uma infraestrutura nova por requisição.

### 4.5 Experimento 5 — indisponibilidade e lentidão

| Cenário | Resultados | Falhas | Tipos | Tempo total (ms) |
| --- | --- | --- | --- | --- |
| Fonte lenta (timeout de 200 ms) | 3 | 1 | timeout | 201,82 |
| Fonte recuperada após lentidão | 4 | 0 | nenhum | 2,75 |
| Fonte desligada | 3 | 1 | conexão | 3,17 |

O agregador nunca retorna erro por causa de uma fonte: ele responde `status: ok`
com os resultados disponíveis e registra a falha. No caso de timeout, o tempo
total fica próximo do limite configurado (200 ms) e não do tempo da fonte lenta.
Após a fonte voltar ao normal, a consulta seguinte já retorna quatro resultados;
o pool descarta a conexão problemática e reabre quando necessário.

### 4.6 Discussão

- A concorrência é vantajosa quando as fontes têm latência independente. Com
  100 ms por fonte, o ganho foi de 3,94× e com 200 ms, 3,97×.
- Sem latência, os tempos ficam próximos e a diferença é dominada por ruído e
  overhead; o ganho consistente aparece com latência independente.
- O atendimento multithread e o pool mantêm a vazão crescente com múltiplos
  clientes, sem erros.
- A tolerância a falhas é parcial: o usuário recebe o que está disponível e é
  informado sobre as fontes que falharam.
- O SQLite com FTS5, índice de preço e conexões somente leitura é suficiente
  para o volume do trabalho e mantém o consumo leve.

### 4.7 Ameaças à validade

- Os experimentos controlados rodam os serviços no mesmo processo, embora em
  sockets e portas distintas; a demonstração usa processos separados.
- Os tempos dependem da máquina e da carga do ambiente; a reprodução deve usar
  o mesmo comando e preferencialmente uma máquina ociosa.
- A latência é simulada com `sleep` antes da consulta ao SQLite; não representa
  a variação real de uma rede externa.

## 5. Conclusão

O trabalho cumpriu os requisitos do Tema 5: quatro farmácias independentes,
comunicação TCP real, consultas sequenciais e concorrentes com threads,
atendimento de múltiplos clientes, protocolo documentado, tratamento de falhas
e experimentos com resultados. A concorrência reduziu o tempo em até 3,97× no
cenário de latência de 200 ms, e o sistema continuou respondendo quando uma
fonte estava desligada ou lenta. A separação modular, os testes automatizados e
a verificação estática (`mypy`, `pyright`, Ruff) dão suporte à manutenção e à
apresentação. Como evolução, o sistema pode incluir cache com invalidação,
métricas distribuídas, novos serviços e uma interface web mais elaborada.

## 6. Referências

- TANENBAUM, Andrew S.; VAN STEEN, Maarten. *Distributed Systems: Principles
  and Paradigms*. 2. ed. Prentice Hall, 2007.
- SOMMERVILLE, Ian. *Software Engineering*. 10. ed. Pearson, 2015.
- PYTHON SOFTWARE FOUNDATION. *socket — Low-level networking interface*.
  <https://docs.python.org/3/library/socket.html>.
- PYTHON SOFTWARE FOUNDATION. *threading — Thread-based parallelism*.
  <https://docs.python.org/3/library/threading.html>.
- PYTHON SOFTWARE FOUNDATION. *sqlite3 — DB-API 2.0 interface for SQLite*.
  <https://docs.python.org/3/library/sqlite3.html>.
- SQLITE. *FTS5 Full-Text Search Extension*.
  <https://www.sqlite.org/fts5.html>.

## Apêndice A — Reprodução

```bash
uv sync
uv run sd-tema5 demo
uv run sd-tema5 experimentos
uv run pytest -q
uv run mypy src tests
uv run pyright
uv run ruff check .
```

Artefatos gerados: `resultados/experimentos.json`, `resultados/tabelas.md`,
`resultados/graficos/*.png`, `docs/experimentos.md`.

## Apêndice B — Divisão sugerida para a apresentação

| Integrante | Bloco |
| --- | --- |
| Gabriel Silva | Problema, objetivos e visão geral do Tema 5 |
| Anthony | Requisitos, casos de uso e critérios de aceitação |
| Luan | Arquitetura, protocolo e SQLite |
| Daniel | Concorrência, experimentos e resultados |
| Isaque | Demonstração prática e conclusão |
