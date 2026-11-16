# Guia de Apresentação — 15 a 20 minutos

**Tema 5 — Agregador de Preços de Farmácias**  
**Grupo V:** Gabriel Silva, Anthony, Luan, Daniel, Isaque

Este guia organiza a apresentação, indica quem fala em cada bloco e traz os
comandos exatos da demonstração. Os slides estão em
[`apresentacao.pptx`](apresentacao.pptx) e o roteiro resumido em
[`apresentacao.md`](apresentacao.md).

## 1. Checklist antes de apresentar

- [ ] `uv sync` executado e ambiente funcionando.
- [ ] `uv run pytest -q` verde (157 testes).
- [ ] `uv run sd-tema5 demo` executado uma vez para validar portas e bancos.
- [ ] Porta do agregador impressa pela demo (normalmente 9106) e 9101–9104 livres (ou usar `--porta-base`).
- [ ] Terminal com fonte legível e largura suficiente para as tabelas.
- [ ] Abrir `docs/experimentos.md` e os gráficos em `resultados/graficos/`.
- [ ] Deixar `uv run sd-tema5 demo --manter` rodando antes da hora, se possível.
- [ ] Plano B: abrir `docs/experimentos.md` e os gráficos já gerados; não regerar os resultados oficiais antes da apresentação.

## 2. Roteiro cronometrado

| Tempo | Bloco | Responsável | Conteúdo |
| --- | --- | --- | --- |
| 0:00–2:00 | Problema e objetivos | Gabriel Silva | Comparação manual de preços, latência das fontes, objetivo do agregador |
| 2:00–5:00 | Requisitos e casos de uso | Anthony | Atores, RF/RNF, UC01/UC02, critérios de aceitação |
| 5:00–8:00 | Arquitetura e protocolo | Luan | Cliente, agregador, 4 farmácias, TCP/JSON, SQLite, FTS5 |
| 8:00–10:00 | Concorrência e decisões | Daniel | Threads, executor, pool, timeout, tratamento de falhas |
| 10:00–15:00 | Demonstração prática | Isaque | `demo --manter`, consulta concorrente/sequencial, cesta, stats, derrubar fonte |
| 15:00–18:00 | Experimentos e resultados | Daniel | Tabelas, gráficos, speedup de 3,99×, ~313 qps, falhas, soma × máximo |
| 18:00–20:00 | Conclusão e perguntas | Gabriel Silva | Lições, limitações, evolução, agradecimentos |

> A ordem pode ser ajustada: se a demo demorar, reduza o bloco de arquitetura
> para 2 minutos e mantenha os resultados.

## 3. Roteiro da demonstração

### 3.1 Subir os serviços

```bash
uv run sd-tema5 demo --manter
```

Saída esperada: quatro farmácias em processos independentes, agregador em uma
porta livre (ex.: 9106), consultas de exemplo e a mensagem “Serviços ativos.
Pressione Ctrl+C para encerrar.”

### 3.2 Em outro terminal — consulta concorrente

```bash
uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo concorrente  # use a porta impressa
```

Mostrar:

- tabela com as quatro farmácias;
- menor preço destacado;
- `Tempo total`, `Soma sequencial` e `Ganho`;
- ausência de falhas.

### 3.3 Consulta sequencial

```bash
uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo sequencial
```

Comparar o tempo total com o concorrente (ex.: ~45 ms vs ~164 ms com latência
de 40 ms por farmácia).

### 3.4 Cesta e ranking

```bash
uv run sd-tema5 cliente --porta 9106 --produtos dipirona paracetamol protetor escova
```

Mostrar o ranking por custo total e a melhor opção por item. Explicar que a
fonte incompleta apareceria como `incompleto` se faltasse um produto.

### 3.5 Estatísticas e pool

```bash
uv run sd-tema5 cliente --porta 9106 --stats
```

Destacar `pool: 4 criadas, 8 reutilizadas`, os modos usados e as falhas.

### 3.6 Falha de uma fonte (opcional, 1 min)

A demo mantém os processos filhos em execução; **não pressione Ctrl+C**, pois
isso encerraria todos os serviços. Em outro terminal, liste os processos e
mate apenas uma farmácia:

```bash
pgrep -af "sd_tema5 farmacia"
# escolha, por exemplo, o processo da Drogaria Popular (porta 9102)
kill <PID_DA_FARMACIA>
```

Depois consulte novamente usando a porta do agregador impressa pela demo
(normalmente `9106`):

```bash
uv run sd-tema5 cliente --porta 9106 --produto dipirona
```

Mostrar que a resposta continua `ok`, com três resultados e a falha indicada.
O agregador continua no ar; a demo só termina quando o apresentador encerra o
processo principal (Ctrl+C no terminal do `demo`).

> Se preferir não interromper a demo ao vivo, use os resultados do experimento 5
> em `docs/experimentos.md` como evidência.

### 3.7 Encerrar

`Ctrl+C` no terminal do `demo` encerra os processos.

## 4. O que dizer em cada slide

1. **Título**: tema, grupo, disciplina, data.
2. **Problema**: consultar várias farmácias manualmente é lento e sujeito a
   falhas; a latência domina o tempo.
3. **Objetivos**: TCP real, 4 farmácias, threads, consolidação, tolerância.
4. **Requisitos**: destacar RF01–RF07 e RNF01–RNF05; dizer que a matriz completa
   está na documentação.
5. **Casos de uso** (slides 5 e 6): fluxo do UC01 e, no slide seguinte, o diagrama
   UML (`docs/diagramas/casos-de-uso.png`); UC02 inclui o UC01 e modos, falha e
   timeout são `«extend»` do UC01.
6. **Arquitetura**: cliente → agregador → 4 farmácias/SQLite; processos
   independentes.
7. **Protocolo**: JSON por linha, keep-alive, Pydantic, erros padronizados.
8. **Concorrência**: executor compartilhado, pool de conexões, timeout por
   fonte, consolidação.
9. **Demonstração**: comandos e o que observar.
10. **Experimentos 1–3**: tabela e gráfico de latência; speedup 3,99×.
11. **Experimentos 4–5**: vazão ~313 qps (satura em 16 clientes); fonte morta durante a consulta.
12. **Experimentos 6–8** (slides 15 a 17, opcionais se faltar tempo): soma × máximo, pool e executor; recursos extras (ordenação, filtros, quantidades).
13. **Qualidade**: 157 testes, mypy/pyright/ruff; estrutura modular.
14. **Conclusão**: ganhos, limitações e evolução.
15. **Perguntas**: obrigado.

## 5. Perguntas prováveis e respostas

**Por que threads e não processos no agregador?**
As consultas são I/O-bound (sockets e SQLite). Threads são suficientes e têm
menos overhead que processos; o servidor de farmácia usa uma thread por conexão
e o agregador um executor compartilhado.

**Por que SQLite?**
É embutido, não exige servidor de banco, cabe em um servidor pequeno e suporta
FTS5 para busca textual com índice. O trabalho não exige concorrência de escrita.

**Como o sistema trata uma farmácia desligada?**
A conexão falha, o agregador registra `tipo: conexao`, descarta a conexão do
pool e retorna os resultados das outras três. No experimento 5 a farmácia é morta
com `SIGKILL` no meio da consulta: a queda é percebida em ~100 ms (quando o
socket fecha), e não só no timeout.

**E se a farmácia estiver lenta?**
O socket tem timeout por requisição; o agregador registra `tipo: timeout` e
segue com as demais. O tempo total fica próximo do timeout, não do tempo da
fonte.

**O que acontece se o cliente enviar JSON inválido?**
O servidor responde `status: erro`, código `protocolo`, e encerra a conexão.
Campos inválidos em JSON válido geram `requisicao_invalida` e a conexão é
mantida.

**Como vocês garantem que não há cache entre requisições?**
Cada consulta executa SQL no SQLite; o pool reutiliza apenas a conexão TCP, não
resultados. Estatísticas mostram pool de conexões, não cache de dados.

**Por que falar de overhead se o concorrente foi até mais rápido?**
Sem latência, as consultas levam menos de 1 ms (0,62 ms vs 0,44 ms); a
diferença absoluta é mínima, embora estatisticamente separada. O ganho grande aparece com latência independente,
que é o cenário realista.

**O que é o “ganho” mostrado no cliente?**
É `sequencial_equivalente_ms / total_ms`, ou seja, a soma dos tempos das fontes
dividida pelo tempo de parede da consulta concorrente.

**Como o ranking da cesta funciona?**
Para cada produto, o agregador escolhe o menor preço em cada farmácia e soma; a
fonte com menor total vence. Se faltar um item, ela aparece como incompleta e
não deve ser considerada a melhor opção.

**Por que o speedup com latências diferentes não chega a 4×? (experimento 6)**
O sequencial paga a *soma* das latências e o concorrente paga a *maior*. Com 30, 80,
150 e 300 ms, a soma é 560 ms e o máximo 300 ms: o limite é 560/300 = 1,87×, e foi isso
que se mediu. O 4× só vale quando as quatro latências são iguais.

**O pool de conexões faz diferença real? (experimento 7)**
Faz, mesmo em loopback: sem pool, o modo sequencial ficou várias vezes mais lento e o
agregador abriu uma conexão por consulta a cada fonte (264 contra 4). A causa provável
é o custo de abrir conexão (handshake, thread e conexão SQLite na farmácia); isso é
hipótese, não foi isolado por medição.

**O que limita a vazão com muitos clientes? (experimentos 4 e 8)**
O executor do agregador: cada consulta usa uma thread por farmácia durante a espera,
então vazão ≤ threads ÷ (4 × latência). Com 64 threads e 50 ms, o teto é 320 qps, e a
vazão estabiliza em ~310 qps a partir de 16 clientes; mais clientes só enfileiram.

**Como funcionam a ordenação, os filtros e as quantidades?**
`--ordenar` (preço, nome, estoque), `--categoria` e `--em-estoque` viajam até a farmácia
e são aplicados no SQL antes do `LIMIT`; `melhor` continua sendo o menor preço. Na cesta,
`dipirona:3 soro:2` faz o total de cada fonte somar preço × quantidade.

**Houve algum defeito encontrado durante o trabalho?**
Sim: com várias conexões ociosas no pool, uma farmácia reiniciada fazia a consulta
seguinte falhar, pois as duas tentativas caíam em conexões obsoletas. Reproduzimos com
um teste e corrigimos descartando as conexões ociosas da fonte na primeira falha.

**Os dados são reais?**
Não; o catálogo é simulado e determinístico, permitindo reproduzir preços,
comparações e experimentos.

## 6. Plano B

Se a demo ao vivo falhar, **não regenere os resultados oficiais** (o comando
`experimentos --rapido` usa menos repetições e substituiria `resultados/` e
`docs/experimentos.md`). Abra os artefatos já gerados:

- `docs/experimentos.md`
- `resultados/tabelas.md`
- `resultados/graficos/*.png`

Se realmente precisar rodar uma verificação, escreva em um diretório temporário:

```bash
uv run sd-tema5 experimentos --rapido --saida /tmp/sd-tema5-plano-b
```

A CLI `sd-tema5 cliente` pode ser testada contra uma instância local; se as
portas estiverem ocupadas, use `--porta-base` no demo.

## 7. Encerramento

Agradecer, lembrar que a documentação completa está em `docs/` e que o código
está no diretório do projeto. Deixar os slides e o relatório abertos para
perguntas.
