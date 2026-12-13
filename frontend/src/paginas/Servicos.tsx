import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { buscar, definirFalha, ErroApi, lerFalha } from '../api';
import { Icone } from '../componentes/Icone';
import { ResumoServicos } from '../componentes/ResumoServicos';
import { ROTULO_CIRCUITO, plural, tempo } from '../formatar';
import type {
  Circuito,
  EstadoServico,
  FalhaSimulada,
  ModoFalha,
  PedidoFalha,
  Politica,
  RespostaBusca,
  RespostaServicos,
} from '../tipos';
import type { Leitura } from '../usePolling';
import { usePolling } from '../usePolling';

// ---------------------------------------------------------------------------
// Textos

const ROTULO_MODO: Record<ModoFalha, string> = {
  normal: 'Normal',
  atraso: 'Atraso',
  indisponivel: 'Fora do ar',
  intermitente: 'Intermitente',
};

function timeoutMs(p: Politica | null): number {
  return (p?.timeout_s ?? 2) * 1000;
}

/** Nome curto da falha, para selos e para a linha do tempo. */
function nomeFalha(f: Pick<FalhaSimulada, 'modo' | 'atraso_ms' | 'falhas_restantes'>): string {
  switch (f.modo) {
    case 'normal':
      return 'funcionando normalmente';
    case 'atraso':
      return `atraso de ${tempo(f.atraso_ms)}`;
    case 'indisponivel':
      return 'fora do ar (erro 503)';
    case 'intermitente':
      return `intermitente (${plural(f.falhas_restantes, 'falha', 'falhas')})`;
  }
}

/** O que o backend vai fazer diante da falha: e isso que o experimento quer observar. */
function efeitoEsperado(modo: ModoFalha, atrasoMs: number, falhas: number, p: Politica | null): string {
  const limite = timeoutMs(p);
  const tentativas = p?.tentativas ?? 3;
  switch (modo) {
    case 'normal':
      return 'A farmácia responde sem atraso nem erro.';
    case 'atraso':
      return atrasoMs >= limite
        ? `Passa do timeout de ${tempo(limite)}: o backend desiste, tenta de novo até ${tentativas} vezes e a busca sai parcial, sem esta farmácia.`
        : `Fica abaixo do timeout de ${tempo(limite)}: a busca demora mais, mas esta farmácia continua aparecendo.`;
    case 'indisponivel':
      return `Cada consulta recebe erro 503 e a busca sai parcial. Depois de ${p?.limite_falhas ?? 5} falhas seguidas o circuito abre e o backend para de chamar esta farmácia.`;
    case 'intermitente':
      return falhas < tentativas
        ? `As próximas ${plural(falhas, 'chamada falha', 'chamadas falham')}; como o backend tenta ${tentativas} vezes, a busca ainda traz esta farmácia (o retry resolve).`
        : `As próximas ${plural(falhas, 'chamada falha', 'chamadas falham')}, mais que as ${tentativas} tentativas: a primeira busca sai sem esta farmácia.`;
  }
}

interface Cenario {
  id: string;
  rotulo: string;
  detalhe: string;
  pedido: PedidoFalha;
}

/** Atalhos que reproduzem os cenarios dos experimentos, calculados a partir da politica do backend. */
function cenarios(p: Politica | null): Cenario[] {
  const limite = timeoutMs(p);
  const tentativas = p?.tentativas ?? 3;
  const lenta = Math.round((limite * 0.6) / 100) * 100;
  const demais = Math.round((limite * 1.5) / 100) * 100;
  return [
    { id: 'lenta', rotulo: 'Lenta', detalhe: `atraso de ${tempo(lenta)}, abaixo do timeout`, pedido: { modo: 'atraso', atraso_ms: lenta } },
    { id: 'timeout', rotulo: 'Estoura o timeout', detalhe: `atraso de ${tempo(demais)}`, pedido: { modo: 'atraso', atraso_ms: demais } },
    { id: 'fora', rotulo: 'Fora do ar', detalhe: 'erro 503 até desativar', pedido: { modo: 'indisponivel' } },
    { id: 'passageira', rotulo: 'Falha passageira', detalhe: `${plural(tentativas - 1, 'falha', 'falhas')}, o retry resolve`, pedido: { modo: 'intermitente', falhas: tentativas - 1 } },
    { id: 'queda', rotulo: 'Queda de 30 s', detalhe: 'fora do ar e volta sozinha', pedido: { modo: 'indisponivel', duracao_s: 30 } },
  ];
}

function descreverPedido(p: PedidoFalha): string {
  const base = nomeFalha({ modo: p.modo, atraso_ms: p.atraso_ms ?? 0, falhas_restantes: p.falhas ?? 0 });
  return p.duracao_s ? `${base} por ${tempo(p.duracao_s * 1000)}` : base;
}

function agora(): string {
  return new Date().toLocaleTimeString('pt-BR');
}

// ---------------------------------------------------------------------------
// Estado das falhas de todas as farmacias, lido junto a cada 2 s

interface EstadoFalha {
  falha: FalhaSimulada | null;
  erro: string | null;
  codigo: number | null;
  /** Momento da leitura: a contagem regressiva parte daqui. */
  lidoEm: number;
}

type Falhas = Record<string, EstadoFalha>;

async function lerTodas(ids: string[], token: string, sinal: AbortSignal): Promise<Falhas> {
  const lidas = await Promise.allSettled(ids.map((id) => lerFalha(id, token, sinal)));
  const lidoEm = Date.now();
  const resultado: Falhas = {};
  lidas.forEach((r, i) => {
    const id = ids[i]!;
    if (r.status === 'fulfilled') resultado[id] = { falha: r.value, erro: null, codigo: null, lidoEm };
    else {
      const e = r.reason as unknown;
      resultado[id] = {
        falha: null,
        erro: e instanceof Error ? e.message : 'não foi possível ler',
        codigo: e instanceof ErroApi ? e.codigo : null,
        lidoEm,
      };
    }
  });
  if (sinal.aborted) throw new DOMException('cancelado', 'AbortError');
  return resultado;
}

/** Segundos que faltam, recalculados a cada segundo entre uma leitura e outra. */
function Contagem({ estado }: { estado: EstadoFalha }) {
  const [, tique] = useState(0);
  const expira = estado.falha?.expira_em_s ?? null;
  useEffect(() => {
    if (expira === null) return;
    const id = setInterval(() => tique((n) => n + 1), 1000);
    return () => clearInterval(id);
  }, [expira]);
  if (expira === null) return <>até você desativar</>;
  const resta = Math.max(0, Math.ceil(expira - (Date.now() - estado.lidoEm) / 1000));
  return <>volta ao normal em {resta} s</>;
}

// ---------------------------------------------------------------------------
// Linha do tempo

type TipoEvento = 'falha' | 'normal' | 'circuito' | 'teste' | 'erro';

interface Evento {
  id: number;
  hora: string;
  tipo: TipoEvento;
  texto: string;
}

function LinhaDoTempo({ eventos, aoLimpar }: { eventos: Evento[]; aoLimpar: () => void }) {
  return (
    <section className="linha-tempo" aria-label="O que mudou">
      <header>
        <h3>O que mudou</h3>
        {eventos.length > 0 && (
          <button type="button" className="link" onClick={aoLimpar}>
            Limpar
          </button>
        )}
      </header>
      {eventos.length === 0 ? (
        <p className="vazio">
          Aqui aparece cada falha ativada ou desativada, as mudanças do circuito e as buscas de teste, com a hora.
        </p>
      ) : (
        <ol>
          {eventos.map((e) => (
            <li key={e.id} className={`evento-${e.tipo}`}>
              <time>{e.hora}</time>
              <span>{e.texto}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

// ---------------------------------------------------------------------------
// Cartao de cada farmacia

interface PropsCartao {
  s: EstadoServico;
  estado: EstadoFalha | undefined;
  politica: Politica | null;
  aoAplicar: (servico: EstadoServico, pedido: PedidoFalha) => Promise<string | null>;
}

function SituacaoFalha({ estado }: { estado: EstadoFalha | undefined }) {
  if (!estado) return <div className="situacao-falha consultando">Consultando a farmácia…</div>;
  if (!estado.falha) {
    return (
      <div className="situacao-falha sem-leitura" role="status">
        <b>Não foi possível ver a falha configurada</b>
        <small>{estado.erro}</small>
      </div>
    );
  }
  const f = estado.falha;
  if (f.modo === 'normal') {
    return (
      <div className="situacao-falha normal">
        <Icone nome="escudo" tamanho={18} />
        <b>Sem falha simulada</b>
      </div>
    );
  }
  return (
    <div className={`situacao-falha ativa modo-${f.modo}`}>
      <Icone nome="raio" tamanho={18} />
      <span>
        <b>Falha ativa: {nomeFalha(f)}</b>
        <small>
          <Contagem estado={estado} />
        </small>
      </span>
    </div>
  );
}

function Cartao({ s, estado, politica, aoAplicar }: PropsCartao) {
  const [modo, setModo] = useState<ModoFalha>('atraso');
  const [atrasoMs, setAtrasoMs] = useState(() => timeoutMs(politica) * 1.5);
  const [falhas, setFalhas] = useState(2);
  const [duracao, setDuracao] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<{ ok: boolean; texto: string } | null>(null);
  const ativa = estado?.falha && estado.falha.modo !== 'normal' ? estado.falha : null;

  useEffect(() => {
    if (!aviso?.ok) return;
    const id = setTimeout(() => setAviso(null), 5000);
    return () => clearTimeout(id);
  }, [aviso]);

  async function aplicar(pedido: PedidoFalha) {
    setEnviando(true);
    setAviso(null);
    const erro = await aoAplicar(s, pedido);
    setEnviando(false);
    setAviso(
      erro
        ? { ok: false, texto: erro }
        : { ok: true, texto: pedido.modo === 'normal' ? 'Voltou ao normal.' : `Ativado: ${descreverPedido(pedido)}.` },
    );
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    const pedido: PedidoFalha = { modo };
    if (modo === 'atraso') pedido.atraso_ms = atrasoMs;
    if (modo === 'intermitente') pedido.falhas = falhas;
    if (duracao !== '' && Number(duracao) > 0) pedido.duracao_s = Number(duracao);
    void aplicar(pedido);
  }

  const classe = ativa ? `servico circuito-${s.circuito} com-falha` : `servico circuito-${s.circuito}`;

  return (
    <article className={classe} aria-label={s.farmacia}>
      <header>
        <h3>{s.farmacia}</h3>
        <span className="selo-circuito">Circuito {ROTULO_CIRCUITO[s.circuito].toLowerCase()}</span>
      </header>
      {s.circuito === 'aberto' && s.nova_tentativa_em_s !== null && (
        <p className="nota-circuito">
          Chamadas suspensas.{' '}
          {s.nova_tentativa_em_s > 0
            ? `Nova tentativa em ${Math.ceil(s.nova_tentativa_em_s)} s.`
            : 'A próxima busca testará a farmácia.'}
        </p>
      )}

      <div className="situacao-linha">
        <SituacaoFalha estado={estado} />
        {ativa && (
          <button type="button" className="secundario" disabled={enviando} onClick={() => void aplicar({ modo: 'normal' })}>
            Desativar
          </button>
        )}
      </div>

      {aviso && (
        <p className={aviso.ok ? 'aviso-acao ok' : 'aviso-acao erro'} role={aviso.ok ? 'status' : 'alert'}>
          {aviso.texto}
        </p>
      )}

      <dl className="numeros">
        <div><dt>Disponibilidade</dt><dd>{s.disponibilidade_pct === null ? '—' : `${s.disponibilidade_pct.toFixed(1)}%`}</dd></div>
        <div><dt>Consultas</dt><dd>{s.consultas}</dd></div>
        <div><dt>Timeouts</dt><dd>{s.timeouts}</dd></div>
        <div><dt>Novas tentativas</dt><dd>{s.novas_tentativas}</dd></div>
        <div><dt>Bloqueadas</dt><dd>{s.bloqueadas_pelo_circuito}</dd></div>
        <div><dt>Tempo médio</dt><dd>{s.tempo_medio_ms === null ? '—' : tempo(s.tempo_medio_ms)}</dd></div>
      </dl>
      <p className="endereco">{s.url}</p>

      <div className="controle-falha">
        <p className="controle-titulo">
          {ativa ? 'Trocar por outra falha' : 'Simular uma falha'}
          {ativa && <small> (substitui a atual)</small>}
        </p>
        <div className="cenarios">
          {cenarios(politica).map((c) => (
            <button
              key={c.id}
              type="button"
              className="cenario"
              disabled={enviando}
              title={efeitoEsperado(c.pedido.modo, c.pedido.atraso_ms ?? 0, c.pedido.falhas ?? 0, politica)}
              onClick={() => void aplicar(c.pedido)}
            >
              <b>{c.rotulo}</b>
              <small>{c.detalhe}</small>
            </button>
          ))}
        </div>

        <details className="personalizar">
          <summary>Personalizar</summary>
          <form onSubmit={enviar}>
            <div className="modos" role="radiogroup" aria-label="Tipo de falha">
              {(['atraso', 'indisponivel', 'intermitente'] as const).map((m) => (
                <label key={m} className={modo === m ? 'modo marcado' : 'modo'}>
                  <input type="radio" name={`modo-${s.servico}`} checked={modo === m} onChange={() => setModo(m)} />
                  {ROTULO_MODO[m]}
                </label>
              ))}
            </div>
            <div className="campos">
              {modo === 'atraso' && (
                <label>
                  Atraso (ms)
                  <input type="number" min={100} max={60000} step={100} value={atrasoMs}
                    onChange={(e) => setAtrasoMs(Number(e.target.value))} />
                </label>
              )}
              {modo === 'intermitente' && (
                <label>
                  Falhas seguidas
                  <input type="number" min={1} max={1000} value={falhas}
                    onChange={(e) => setFalhas(Number(e.target.value))} />
                </label>
              )}
              <label>
                Duração (s)
                <input type="number" min={1} max={3600} placeholder="até desativar" value={duracao}
                  onChange={(e) => setDuracao(e.target.value)} />
              </label>
            </div>
            <div className="duracoes" aria-label="Durações rápidas">
              {[['', 'sem limite'], ['30', '30 s'], ['60', '1 min'], ['300', '5 min']].map(([v, r]) => (
                <button key={r} type="button" className={duracao === v ? 'pilula marcada' : 'pilula'} onClick={() => setDuracao(v!)}>
                  {r}
                </button>
              ))}
            </div>
            <p className="efeito">
              <Icone nome="ajuda" tamanho={14} /> {efeitoEsperado(modo, atrasoMs, falhas, politica)}
            </p>
            <button type="submit" disabled={enviando}>
              {enviando ? 'Aplicando…' : ativa ? 'Trocar falha' : 'Aplicar'}
            </button>
          </form>
        </details>
      </div>
    </article>
  );
}

// ---------------------------------------------------------------------------
// Pagina

type Teste = { tipo: 'rodando' } | { tipo: 'ok'; resposta: RespostaBusca } | { tipo: 'erro'; mensagem: string };

export function Servicos({ leitura, ativo }: { leitura: Leitura<RespostaServicos>; ativo: boolean }) {
  const [token, setToken] = useState(() => sessionStorage.getItem('admin-token') ?? '');
  const [versao, setVersao] = useState(0);
  const [eventos, setEventos] = useState<Evento[]>([]);
  const [termo, setTermo] = useState('dipirona');
  const [teste, setTeste] = useState<Teste | null>(null);
  const [restaurando, setRestaurando] = useState(false);
  const contador = useRef(0);

  const dados = leitura.dados;
  const politica = dados?.politica ?? null;
  const ids = dados?.servicos.map((s) => s.servico) ?? [];
  const chaveIds = ids.join(',');

  const ler = useCallback(
    (sinal: AbortSignal) => lerTodas(chaveIds ? chaveIds.split(',') : [], token, sinal),
    [chaveIds, token],
  );
  const lidas = usePolling(ler, 2000, ativo && ids.length > 0, `${token}:${versao}:${chaveIds}`);
  const falhas = lidas.dados ?? {};

  const registrar = useCallback((tipo: TipoEvento, texto: string) => {
    contador.current += 1;
    const novo = { id: contador.current, hora: agora(), tipo, texto };
    setEventos((lista) => [novo, ...lista].slice(0, 30));
  }, []);

  // Mudancas que nao partiram desta tela: fim da duracao, roteiro de experimento, outra pessoa.
  const proprias = useRef<Record<string, number>>({});
  const anteriores = useRef<Record<string, string>>({});
  useEffect(() => {
    if (!dados) return;
    for (const s of dados.servicos) {
      const f = falhas[s.servico]?.falha;
      if (!f) continue;
      const assinatura = `${f.modo}:${f.atraso_ms}`;
      const antes = anteriores.current[s.servico];
      anteriores.current[s.servico] = assinatura;
      if (antes === undefined || antes === assinatura) continue;
      if (Date.now() - (proprias.current[s.servico] ?? 0) < 4000) continue;
      if (f.modo === 'normal') registrar('normal', `${s.farmacia} voltou ao normal (fim da duração ou desativada fora desta tela)`);
      else registrar('falha', `${s.farmacia}: ${nomeFalha(f)} (ativada fora desta tela)`);
    }
    // So reage a novas leituras das falhas.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lidas.dados]);

  const circuitos = useRef<Record<string, Circuito>>({});
  useEffect(() => {
    if (!dados) return;
    for (const s of dados.servicos) {
      const antes = circuitos.current[s.servico];
      circuitos.current[s.servico] = s.circuito;
      if (antes && antes !== s.circuito) {
        registrar('circuito', `${s.farmacia}: circuito ${ROTULO_CIRCUITO[antes].toLowerCase()} → ${ROTULO_CIRCUITO[s.circuito].toLowerCase()}`);
      }
    }
  }, [dados, registrar]);

  const aplicar = useCallback(
    async (s: EstadoServico, pedido: PedidoFalha): Promise<string | null> => {
      proprias.current[s.servico] = Date.now();
      try {
        await definirFalha(s.servico, pedido, token);
        registrar(pedido.modo === 'normal' ? 'normal' : 'falha',
          pedido.modo === 'normal' ? `${s.farmacia} voltou ao normal` : `${s.farmacia}: ${descreverPedido(pedido)}`);
        setVersao((v) => v + 1);
        return null;
      } catch (e) {
        const mensagem = e instanceof Error ? e.message : 'não foi possível aplicar';
        registrar('erro', `${s.farmacia}: não aplicou (${mensagem})`);
        return mensagem;
      }
    },
    [token, registrar],
  );

  const comFalha = (dados?.servicos ?? []).filter((s) => {
    const f = falhas[s.servico]?.falha;
    return f && f.modo !== 'normal';
  });

  async function restaurarTodas() {
    setRestaurando(true);
    await Promise.all(comFalha.map((s) => aplicar(s, { modo: 'normal' })));
    setRestaurando(false);
  }

  async function testar(evento: FormEvent) {
    evento.preventDefault();
    const nome = termo.trim();
    if (!nome) return;
    setTeste({ tipo: 'rodando' });
    try {
      const resposta = await buscar(nome);
      setTeste({ tipo: 'ok', resposta });
      const ok = resposta.servicos.filter((x) => x.status === 'sucesso').length;
      registrar('teste', `Busca de teste “${nome}”: ${ok} de ${resposta.servicos.length} responderam em ${tempo(resposta.tempo_ms)}`);
    } catch (e) {
      setTeste({ tipo: 'erro', mensagem: e instanceof Error ? e.message : 'falhou' });
    }
  }

  function guardar(valor: string) {
    setToken(valor);
    sessionStorage.setItem('admin-token', valor);
  }

  const leituras = Object.values(falhas);
  const recusado = leituras.length > 0 && leituras.every((l) => l.codigo === 401 || l.codigo === 403);
  const situacaoToken = !lidas.dados
    ? null
    : recusado
      ? leituras[0]!.codigo === 403
        ? { classe: 'texto-erro', texto: 'Informe o token: fora da máquina do backend ele é obrigatório.' }
        : { classe: 'texto-erro', texto: 'Token recusado pelo backend.' }
      : { classe: 'texto-ok', texto: token ? 'Token aceito.' : 'Acesso liberado (backend local).' };

  return (
    <>
      <div className="painel-falhas">
        <section className="falhas-agora" aria-label="Falhas ativas agora">
          <header>
            <h3>Falhas ativas agora</h3>
            {comFalha.length > 0 && (
              <button type="button" className="secundario" disabled={restaurando} onClick={() => void restaurarTodas()}>
                {restaurando ? 'Restaurando…' : 'Restaurar todas'}
              </button>
            )}
          </header>
          <ul>
            {(dados?.servicos ?? []).map((s) => {
              const estado = falhas[s.servico];
              const f = estado?.falha;
              const classe = !f ? 'sem-leitura' : f.modo === 'normal' ? 'normal' : `ativa modo-${f.modo}`;
              return (
                <li key={s.servico} className={classe}>
                  <span className="ponto" aria-hidden="true" />
                  <b>{s.farmacia}</b>
                  <span>
                    {!estado ? 'consultando…' : !f ? 'sem leitura' : f.modo === 'normal' ? 'normal' : nomeFalha(f)}
                  </span>
                  {f && f.modo !== 'normal' && estado && (
                    <small>
                      <Contagem estado={estado} />
                    </small>
                  )}
                </li>
              );
            })}
          </ul>
          {dados && comFalha.length === 0 && lidas.dados && (
            <p className="nota">Nenhuma falha simulada: as quatro farmácias funcionam normalmente.</p>
          )}
        </section>

        <section className="politica" aria-label="Política do backend">
          <h3>Como o backend reage</h3>
          {politica ? (
            <ul className="politica-itens">
              <li><b>{tempo(politica.timeout_s * 1000)}</b><span>timeout por tentativa</span></li>
              <li><b>{politica.tentativas}×</b><span>tentativas (espera {tempo(politica.intervalo_s * 1000)}, dobrando)</span></li>
              <li><b>{politica.limite_falhas}</b><span>falhas seguidas abrem o circuito</span></li>
              <li><b>{tempo(politica.tempo_aberto_s * 1000)}</b><span>até testar de novo</span></li>
            </ul>
          ) : (
            <p>{leitura.erro ?? 'Carregando…'}</p>
          )}
          <label className="token">
            Token de administração
            <input type="password" value={token} autoComplete="off"
              placeholder="vazio se o backend roda na sua máquina"
              onChange={(e) => guardar(e.target.value)} />
            {situacaoToken && <small className={situacaoToken.classe}>{situacaoToken.texto}</small>}
          </label>
        </section>
      </div>

      <div className="painel-teste">
        <section className="teste-busca" aria-label="Testar uma busca">
          <h3>Testar uma busca</h3>
          <p className="nota">Depois de ativar uma falha, rode uma busca para ver o efeito em cada farmácia.</p>
          <form onSubmit={testar}>
            <label htmlFor="termo-teste" className="so-leitor">Termo da busca de teste</label>
            <input id="termo-teste" type="search" value={termo} onChange={(e) => setTermo(e.target.value)} />
            <button type="submit" disabled={teste?.tipo === 'rodando' || !termo.trim()}>
              {teste?.tipo === 'rodando' ? 'Buscando…' : 'Testar busca'}
            </button>
          </form>
          <div aria-live="polite">
            {teste?.tipo === 'erro' && <p className="erro-campo">{teste.mensagem}</p>}
            {teste?.tipo === 'ok' && (
              <>
                <p className="sumario">
                  {teste.resposta.status === 'completo' ? 'Completa' : teste.resposta.status === 'parcial' ? 'Parcial' : 'Sem resposta'}
                  {' · '}
                  {plural(teste.resposta.total, 'produto', 'produtos')} em {tempo(teste.resposta.tempo_ms)}
                </p>
                <ResumoServicos servicos={teste.resposta.servicos} />
              </>
            )}
          </div>
        </section>
        <LinhaDoTempo eventos={eventos} aoLimpar={() => setEventos([])} />
      </div>

      <div className="servicos">
        {dados?.servicos.map((s) => (
          <Cartao key={s.servico} s={s} estado={falhas[s.servico]} politica={politica} aoAplicar={aplicar} />
        ))}
      </div>
    </>
  );
}
