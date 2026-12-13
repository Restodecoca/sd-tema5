# Experimentos do Trabalho 2

Roteiros dos seis experimentos do enunciado (seção 9). Cada um sobe quatro farmácias e o
backend como **processos independentes**, em portas próprias (19200-19203 e 19210), usa o
backend por HTTP como um cliente qualquer e grava as medidas, tabelas e gráficos.

```bash
uv run python -m experimentos executar              # os seis, perfil completo (~15 min)
uv run python -m experimentos executar --exp 4 6    # só alguns
uv run python -m experimentos executar --rapido     # confere o roteiro em ~1 min (não vale como resultado)
uv run python -m experimentos relatorio             # refaz tabelas e gráficos a partir do JSON
```

Deixe a máquina parada durante a execução completa: os processos disputam CPU, e qualquer outra
carga distorce os tempos.

## O que cada experimento faz

| Nº | Cenário | Medida |
| --- | --- | --- |
| 1 | 40 buscas com tudo no ar | tempo de cada serviço, do backend e do cliente; soma dos serviços (se fossem em sequência); produtos por termo |
| 2 | atraso de 0 a 2,5 s em um serviço e em todos (timeout de 2 s, circuito desativado) | tempo da busca, resultado completo ou parcial, tentativas |
| 3 | serviço fora: HTTP 503, processo morto e processo morto no meio da consulta | resultados parciais, demais serviços, tempo, falha registrada |
| 4 | atraso de 6 s por 21 s num serviço, com e sem Circuit Breaker | tempo na falha, chamadas ao serviço, buscas bloqueadas, tempos de abertura e fechamento |
| 5 | 1 a 100 clientes simultâneos, com serviços normais e com um lento | vazão (média e IC de 95% entre 5 rodadas), latência média, P95, falhas |
| 6 | processo morto (SIGKILL), 14 s depois religado, backend intocado | marcos da queda e da recuperação, transições do circuito |

## Saída (`resultados/trabalho2/`)

| Arquivo | Conteúdo |
| --- | --- |
| `experimentos.json` | todas as medidas brutas e os resumos |
| `tabelas.md` | tabelas prontas para o relatório |
| `graficos/exp1_tempos.png` … `exp6_recuperacao.png` | seis gráficos |
| `logs/*.jsonl` | registro de falhas do backend em cada experimento (não versionado) |

## Dados

Usa os bancos coletados em `dados/*.sqlite` (copiados para uma pasta temporária; os originais não
são tocados). Sem eles, gera dados sintéticos com semente fixa. Force com
`--dados reais|sinteticos`; a origem usada fica em `meta` no JSON.

## Cuidados ao interpretar

- Tudo roda na mesma máquina: o gerador de carga, o backend e as farmácias disputam CPU. Os
  valores absolutos do experimento 5 dependem dela.
- Nos experimentos 2 e 3 o Circuit Breaker é desativado (limite de 10.000 falhas) para isolar o
  efeito de timeout e retry; no 4 ele é comparado ligado e desligado.
- O experimento 5 já apontou um problema real: o limite padrão de 100 conexões do cliente HTTP do
  backend fazia buscas simultâneas esperarem numa fila que contava dentro do timeout. Com um
  serviço lento e 100 clientes, 2.421 de 2.500 buscas saíram incompletas e os quatro circuitos
  abriram, mesmo com três farmácias saudáveis. O limite subiu para 1.000 conexões e as falhas
  dessa série desapareceram.

## Contra os dois servidores

`experimentos.remoto` roda os mesmos seis cenários na aplicação publicada, como um cliente de fora.
Ele pede o `ADMIN_TOKEN` (ou lê a variável de ambiente), grava em `resultados/trabalho2-remoto/`
e desliga as falhas simuladas ao terminar.

```bash
uv run python -m experimentos.remoto                # os seis
uv run python -m experimentos.remoto --exp 1 4      # só alguns
uv run python -m experimentos.remoto --rapido       # confere o roteiro
```

Diferenças em relação à execução local:

| Nº | Como é feito nos servidores |
| --- | --- |
| 1 | mede também buscas depois de uma pausa (o backend abre conexão nova) |
| 2 e 3 | Circuit Breaker ligado, com a contagem zerada antes de cada busca com falha |
| 3 | só HTTP 503 (não há como matar um processo de fora) |
| 4 | só com Circuit Breaker |
| 5 | até 25 clientes, porque o servidor 1 hospeda outras coisas |
| 6 | quem executa clica em Stop e Start no `farmacias-azure` do Dokploy quando o roteiro pede |

Não use a aplicação durante a execução: outras buscas mudam o estado dos circuitos.
