import { ROTULO_CIRCUITO } from '../formatar';
import type { Leitura } from '../usePolling';
import type { RespostaServicos } from '../tipos';

/** Situacao ao vivo de cada farmacia: estado do circuito e disponibilidade medida. */
export function BarraServicos({ leitura }: { leitura: Leitura<RespostaServicos> }) {
  if (!leitura.dados) {
    return (
      <p className={leitura.erro ? 'estado-backend erro' : 'estado-backend'} role="status">
        {leitura.erro ?? 'Conectando ao backend…'}
      </p>
    );
  }
  return (
    <ul className="barra-servicos" aria-label="Situação das farmácias">
      {leitura.dados.servicos.map((s) => (
        <li key={s.servico} className={`chip circuito-${s.circuito}`}>
          <strong>{s.farmacia}</strong>
          <span>
            Circuito {ROTULO_CIRCUITO[s.circuito].toLowerCase()}
            {s.disponibilidade_pct !== null && ` · ${s.disponibilidade_pct.toFixed(0)}% disponível`}
          </span>
        </li>
      ))}
      {leitura.erro && (
        <li className="chip circuito-aberto" role="status">
          <strong>Backend</strong>
          <span>sem resposta</span>
        </li>
      )}
    </ul>
  );
}
