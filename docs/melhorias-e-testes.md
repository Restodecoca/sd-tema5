# Melhorias realizadas e testes executados

Registro do que foi alterado no projeto depois da primeira versão (commit
`e0b0479`) e de como cada alteração foi verificada. Números de desempenho vêm de
`resultados/experimentos.json` (execução completa de `uv run sd-tema5 experimentos`).

## 1. O que foi feito

### 1.1 Prioridade alta (aderência ao enunciado)

| # | Melhoria | Resultado |
| --- | --- | --- |
| 1 | **Experimento 5 derruba a fonte durante a consulta.** A farmácia D leva 400 ms para responder e é morta com `SIGKILL` aos 100 ms. | A queda é percebida em ~101 ms (socket fechado), sem esperar timeout; a consulta termina em ~400 ms com 3 resultados e falha `conexao`. Depois de reiniciar D na mesma porta, a consulta seguinte volta a ter 4 resultados. |
| 2 | **Experimentos com processos independentes reais.** Cada cenário sobe 4 farmácias e o agregador como processos (`sd-tema5 farmacia` / `agregador`). | Coerente com a arquitetura exigida. Speedup de 3,94× a 3,99× nas latências de 25 a 200 ms. |
| 3 | **Catálogo e cesta de farmácia.** Itens de supermercado trocados por medicamentos, saúde e higiene (17 produtos); cesta de demonstração `dipirona paracetamol protetor escova`. | Testes, web, demo, README, protocolo e slides atualizados. |
| 4 | **Diagrama de casos de uso UML de verdade** (atores, fronteira, `«include»`, `«extend»`), gerado por `scripts/gerar_diagramas.py`. | `docs/diagramas/casos-de-uso.png`; slide novo; `requisitos.md` e `modelagem.md` alinhados. |

### 1.2 Prioridade média (análise mais forte)

| Melhoria | Resultado principal |
| --- | --- |
| **Experimento 6 — latências diferentes com jitter** (30, 80, 150 e 300 ms, ±10 ms) | Sequencial 563,6 ms (soma = 560); concorrente 301,3 ms (máximo = 300); speedup 1,87× = teórico. O limite de 4× só vale com latências iguais. |
| **Experimento 7 — pool ligado e desligado** | Com pool: 4 conexões TCP, 0,99 ms (seq.) e 0,67 ms (conc.). Sem pool: 264 conexões, 3,40 ms e 1,46 ms. A causa provável é o custo de abrir conexão (hipótese, não isolada). |
| **Experimento 8 — saturação do executor** (16 clientes) | Vazão acompanha `threads ÷ (4 × 50 ms)`: 19,8 / 39,5 / 79,0 / 157,0 / 292,9 qps com 4 / 8 / 16 / 32 / 64 threads. |
| **Experimento 4 estendido a 64 clientes** | Vazão de 19,5 a ~313 qps; estabiliza a partir de 16 clientes (limite do executor). 0 erros. |
| **Rigor estatístico** | IC de 95% (t de Student) nas médias; 3 rodadas independentes por ponto nos experimentos 4 e 8. |
| **Gráficos novos** | `falhas_deteccao.png`, `latencias_heterogeneas.png`, `saturacao_executor.png`; barras de erro em `throughput_clientes.png`. |

### 1.3 Funcionalidades opcionais

| Funcionalidade | Uso |
| --- | --- |
| Ordenação por preço (padrão), nome ou estoque | `--ordenar preco\|nome\|estoque`; `melhor` continua sendo o menor preço |
| Filtro por categoria e por estoque | `--categoria higiene`, `--em-estoque`; aplicados no SQL antes do `LIMIT` |
| Cesta com quantidades | `--produtos dipirona:3 soro:2`; total = soma de preço × quantidade |
| Resposta parcial com prazo global | consulta concorrente não passa de `timeout_s` (+0,1 s); fonte presa vira `timeout` |
| Jitter na latência artificial | `sd-tema5 farmacia --jitter-ms` |
| Frontend web | controles de ordenação, categoria, estoque e quantidades |

### 1.4 Defeito encontrado e corrigido

Com várias conexões ociosas no pool, uma farmácia reiniciada fazia a consulta
seguinte falhar: as duas tentativas se gastavam em conexões obsoletas. O defeito foi
**reproduzido por um teste antes da correção**
(`test_pool_se_recupera_quando_a_fonte_volta_com_varias_conexoes_ociosas`). A correção
descarta todas as conexões ociosas da fonte na primeira falha
(`PoolConexoes.descartar_ociosas`) e limita a espera por conexão livre ao prazo.

### 1.5 Documentação e slides

`README.md`, `requisitos.md` (RF17–RF20, critérios 11 e 12), `protocolo.md` (novos campos),
`relatorio.md` (seção 4 reescrita com 8 experimentos), `experimentos.md` (gerado),
`apresentacao.md`, `guia-apresentacao.md` (novas perguntas e respostas) e o deck
`apresentacao.pptx` (19 slides; os slides 15 a 17 são opcionais se faltar tempo).

## 2. O que foi testado

### 2.1 Portão de qualidade

| Verificação | Resultado |
| --- | --- |
| `ruff check` e `ruff format --check` | sem erros |
| `mypy` strict (`src`, `tests`) | sem erros |
| `pyright` strict | 0 erros |
| `pytest` | **152 testes passam** (eram 118 na versão inicial) |
| `pytest` repetido 5 vezes seguidas | 152 passaram nas 5 (sem testes instáveis) |
| Cópia limpa (só arquivos versionados, `uv sync` do zero) | testes, ruff, mypy, pyright e geradores de slides/diagrama passam |

### 2.2 Testes automatizados novos

- **Banco:** ordenação por nome e estoque, filtro de categoria (caixa e acentos), filtro de
  estoque, filtros antes do `LIMIT`, critério inválido rejeitado (proteção contra injeção).
- **Farmácia:** ordenação e filtros pelo protocolo, critério inválido, jitter.
- **Mensagens:** `quantidades` e filtros válidos e inválidos.
- **Agregador:** ordenação mantendo o menor preço em `melhor`, filtro de categoria, quantidades
  ponderando o ranking, quantidades de tamanho errado, prazo global com pool esgotado,
  recuperação do pool após reinício.
- **CLI/cliente:** `produto:quantidade`, quantidade inválida, `--ordenar`, `--categoria`, `--em-estoque`.
- **Experimentos:** fonte morta durante a consulta, IC95%, geração dos 6 gráficos.

### 2.3 Cenários reais (5 processos independentes, 39 checagens)

Todos passaram; o único FAIL da execução foi o escape de `$` no `grep` do próprio script,
confirmado como falso negativo ao ler a saída real (Drogaria Popular, R$ 58,10, em 1º).

- Consulta concorrente e sequencial, busca com acento e caixa diferentes, produto inexistente.
- Cesta com e sem quantidades; fonte incompleta marcada (desodorante ausente em D).
- Ordenação por estoque e nome; categoria (inclusive `HIGIENE` em maiúsculas); `--em-estoque`.
- `stats` com reuso do pool; modo interativo; `--sem-pool --max-workers 8`.
- Erros: quantidade inválida (exit 1), `--ordenar` inválido (exit 2), agregador fora do ar
  (exit 1, sem traceback), JSON inválido (fecha a conexão), campo extra, operação desconhecida,
  `quantidades` de tamanho errado.
- Falhas: farmácia B morta com `kill -9` (resposta parcial, falha `conexao`), reiniciada na
  mesma porta (volta a 4 resultados); farmácia C encerrada com `SIGTERM` (código 0) e reiniciada;
  farmácia D lenta (1500 ms) com timeout de 0,3 s nos modos concorrente e sequencial, e cliente
  utilizável depois; `SIGTERM` no agregador (código 0). Nenhum traceback nos logs.

### 2.4 Outras verificações

- Bateria completa dos 8 experimentos: 0 erros de clientes em todos os pontos.
- `experimentos --rapido --saida <diretório temporário>`: roda sem alterar os resultados oficiais.
- Demonstração real (`sd-tema5 demo`) e frontend Streamlit (teste headless com serviços reais).
- Sem segredos, arquivos `.db`/`.log` ou termos de supermercado nos arquivos versionados.

## 3. Limitações conhecidas

- `docs/apresentacao.pdf` não foi regenerado (sem LibreOffice no ambiente); reexportar a partir
  do `.pptx`.
- Os slides 13 e 15 a 17 foram conferidos só por heurística de tamanho, não renderizados.
- O frontend web foi testado de forma automatizada, não no navegador.
- Os números dependem da máquina; todos os processos rodam em loopback (veja a seção 4.10 do relatório).
