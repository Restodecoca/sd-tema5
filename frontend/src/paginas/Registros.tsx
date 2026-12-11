import { useState } from 'react';
import { listarRegistros } from '../api';
import { ROTULO_CIRCUITO, ROTULO_SITUACAO, hora, plural, tempo } from '../formatar';
import type { Leitura } from '../usePolling';
import { usePolling } from '../usePolling';
import type { Evento, RespostaServicos } from '../tipos';

function Linha({ evento, nomes }: { evento: Evento; nomes: Record<string, string> }) {
  const nome = nomes[evento.servico] ?? evento.servico;
  if (evento.tipo === 'circuito') {
    return (
      <tr className={`circuito-${evento.para}`}>
        <td>{hora(evento.momento)}</td>
        <td>{nome}</td>
        <td colSpan={4}>
          <strong>
            Circuito: {ROTULO_CIRCUITO[evento.de].toLowerCase()} → {ROTULO_CIRCUITO[evento.para].toLowerCase()}
          </strong>{' '}
          <small>({evento.motivo})</small>
        </td>
      </tr>
    );
  }
  return (
    <tr className={evento.situacao === 'sucesso' ? 'ok' : 'falhou'}>
      <td>{hora(evento.momento)}</td>
      <td>{nome}</td>
      <td>
        {ROTULO_SITUACAO[evento.situacao]}
        {evento.tentativas.length > 1 && (
          <details>
            <summary>{plural(evento.tentativas.length, 'tentativa', 'tentativas')}</summary>
            <ol>
              {evento.tentativas.map((t) => (
                <li key={t.numero}>
                  {ROTULO_SITUACAO[t.situacao]} em {tempo(t.tempo_ms)}
                  {t.detalhe && <small> — {t.detalhe}</small>}
                </li>
              ))}
            </ol>
          </details>
        )}
      </td>
      <td>{tempo(evento.tempo_ms)}</td>
      <td>{ROTULO_CIRCUITO[evento.circuito].toLowerCase()}</td>
      <td>“{evento.termo}”</td>
    </tr>
  );
}

export function Registros({ leitura, ativo }: { leitura: Leitura<RespostaServicos>; ativo: boolean }) {
  const [apenasFalhas, setApenasFalhas] = useState(false);
  const registros = usePolling((sinal) => listarRegistros(apenasFalhas, sinal), 2000, ativo, apenasFalhas);
  const nomes = Object.fromEntries((leitura.dados?.servicos ?? []).map((s) => [s.servico, s.farmacia]));

  return (
    <>
      <div className="filtros">
        <label>
          <input type="checkbox" checked={apenasFalhas} onChange={(e) => setApenasFalhas(e.target.checked)} />{' '}
          Mostrar só falhas e mudanças do circuito
        </label>
        <small>Os 100 eventos mais recentes, atualizados a cada 2 s. Com o Postgres configurado o histórico completo fica no banco; sempre há uma cópia em dados/backend/registro.jsonl.</small>
      </div>
      {registros.erro && <p className="erro-campo" role="alert">{registros.erro}</p>}
      {registros.dados?.aviso && (
        <p className="aviso parcial" role="status">
          {registros.dados.aviso}
        </p>
      )}
      {registros.dados && registros.dados.eventos.length === 0 && <p className="vazio">Nenhum evento ainda. Faça uma busca.</p>}
      {registros.dados && registros.dados.eventos.length > 0 && (
        <div className="tabela-rolavel">
          <table>
            <thead>
              <tr><th>Hora</th><th>Farmácia</th><th>Situação</th><th>Tempo</th><th>Circuito</th><th>Busca</th></tr>
            </thead>
            <tbody>
              {registros.dados.eventos.map((e, i) => (
                <Linha key={`${e.momento}-${e.servico}-${i}`} evento={e} nomes={nomes} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
