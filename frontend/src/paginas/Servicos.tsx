import { useState, type FormEvent } from 'react';
import { definirFalha, lerFalha } from '../api';
import { ROTULO_CIRCUITO, plural, tempo } from '../formatar';
import type { Leitura } from '../usePolling';
import { usePolling } from '../usePolling';
import type {
  EstadoServico,
  FalhaSimulada,
  ModoFalha,
  PedidoFalha,
  RespostaServicos,
} from '../tipos';

const MODOS: { id: ModoFalha; rotulo: string }[] = [
  { id: 'atraso', rotulo: 'Atraso' },
  { id: 'indisponivel', rotulo: 'Indisponível' },
  { id: 'intermitente', rotulo: 'Intermitente' },
];

function descreverFalha(falha: FalhaSimulada): string {
  const prazo = falha.expira_em_s !== null ? ` (volta ao normal em ${Math.ceil(falha.expira_em_s)} s)` : '';
  switch (falha.modo) {
    case 'normal':
      return 'Funcionando normalmente';
    case 'atraso':
      return `Atraso de ${tempo(falha.atraso_ms)} em cada resposta${prazo}`;
    case 'indisponivel':
      return `Indisponível: responde erro 503${prazo}`;
    case 'intermitente':
      return `Falhará mais ${plural(falha.falhas_restantes, 'requisição', 'requisições')} e se recupera${prazo}`;
  }
}

function ControleFalha({ servico, token, ativo }: { servico: string; token: string; ativo: boolean }) {
  const [modo, setModo] = useState<ModoFalha>('atraso');
  const [atrasoMs, setAtrasoMs] = useState(3000);
  const [falhas, setFalhas] = useState(3);
  const [duracao, setDuracao] = useState('');
  const [versao, setVersao] = useState(0);
  const [erro, setErro] = useState<string | null>(null);
  const atual = usePolling((sinal) => lerFalha(servico, token, sinal), 2000, ativo, `${token}:${versao}`);

  async function aplicar(pedido: PedidoFalha) {
    setErro(null);
    try {
      await definirFalha(servico, pedido, token);
      setVersao((v) => v + 1);
    } catch (e) {
      setErro(e instanceof Error ? e.message : 'não foi possível aplicar');
    }
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    const pedido: PedidoFalha = { modo };
    if (modo === 'atraso') pedido.atraso_ms = atrasoMs;
    if (modo === 'intermitente') pedido.falhas = falhas;
    if (duracao !== '' && Number(duracao) > 0) pedido.duracao_s = Number(duracao);
    void aplicar(pedido);
  }

  return (
    <form className="controle-falha" onSubmit={enviar}>
      <p className="falha-atual" aria-live="polite">
        {atual.dados
          ? descreverFalha(atual.dados)
          : (atual.erro ?? 'Consultando o serviço…')}
        {atual.dados && atual.erro && <small> — {atual.erro}</small>}
      </p>
      <fieldset>
        <legend>Provocar falha</legend>
        <div className="modos" role="radiogroup">
          {MODOS.map((m) => (
            <label key={m.id} className={modo === m.id ? 'modo marcado' : 'modo'}>
              <input type="radio" name={`modo-${servico}`} checked={modo === m.id} onChange={() => setModo(m.id)} />
              {m.rotulo}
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
            Duração (s, opcional)
            <input type="number" min={1} max={3600} placeholder="até desativar" value={duracao}
              onChange={(e) => setDuracao(e.target.value)} />
          </label>
        </div>
      </fieldset>
      <div className="acoes">
        <button type="submit">Aplicar</button>
        <button type="button" className="secundario" onClick={() => void aplicar({ modo: 'normal' })}>
          Voltar ao normal
        </button>
      </div>
      {erro && <p className="erro-campo" role="alert">{erro}</p>}
    </form>
  );
}

function Cartao({ s, token, ativo }: { s: EstadoServico; token: string; ativo: boolean }) {
  return (
    <article className={`servico circuito-${s.circuito}`}>
      <header>
        <h3>{s.farmacia}</h3>
        <span className="selo-circuito">Circuito {ROTULO_CIRCUITO[s.circuito].toLowerCase()}</span>
      </header>
      {s.circuito === 'aberto' && s.nova_tentativa_em_s !== null && (
        <p className="nota-circuito">
          Chamadas suspensas.{' '}
          {s.nova_tentativa_em_s > 0
            ? `Nova tentativa em ${Math.ceil(s.nova_tentativa_em_s)} s.`
            : 'A próxima busca testará o serviço.'}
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
      <ControleFalha servico={s.servico} token={token} ativo={ativo} />
    </article>
  );
}

export function Servicos({ leitura, ativo }: { leitura: Leitura<RespostaServicos>; ativo: boolean }) {
  const [token, setToken] = useState(() => sessionStorage.getItem('admin-token') ?? '');
  const dados = leitura.dados;

  function guardar(valor: string) {
    setToken(valor);
    sessionStorage.setItem('admin-token', valor);
  }

  return (
    <>
      <div className="politica">
        {dados ? (
          <p>
            <strong>Política do backend:</strong> timeout de {tempo(dados.politica.timeout_s * 1000)} por
            tentativa, até {dados.politica.tentativas} tentativas (espera de{' '}
            {tempo(dados.politica.intervalo_s * 1000)}, dobrando a cada uma); o circuito abre com{' '}
            {dados.politica.limite_falhas} falhas seguidas e testa de novo após{' '}
            {tempo(dados.politica.tempo_aberto_s * 1000)}.
          </p>
        ) : (
          <p>{leitura.erro ?? 'Carregando…'}</p>
        )}
        <label className="token">
          Token de administração
          <input type="password" value={token} autoComplete="off"
            placeholder="vazio se o backend roda na sua máquina"
            onChange={(e) => guardar(e.target.value)} />
        </label>
      </div>
      <div className="servicos">
        {dados?.servicos.map((s) => <Cartao key={s.servico} s={s} token={token} ativo={ativo} />)}
      </div>
    </>
  );
}
