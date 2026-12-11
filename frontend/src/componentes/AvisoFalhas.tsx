import { ROTULO_SITUACAO, plural, tempo } from '../formatar';
import type { RespostaBusca } from '../tipos';

/** Diz ao usuario quais farmacias nao responderam e por que. Nada aparece se todas responderam. */
export function AvisoFalhas({ resposta }: { resposta: RespostaBusca }) {
  const falhas = resposta.servicos.filter((s) => s.status === 'erro');
  if (falhas.length === 0) return null;
  const total = resposta.servicos.length;
  const titulo =
    resposta.status === 'indisponivel'
      ? 'Nenhuma farmácia respondeu. Tente novamente em instantes.'
      : `Resultado parcial: ${plural(falhas.length, 'farmácia não respondeu', 'farmácias não responderam')} (${total - falhas.length} de ${total} responderam).`;
  return (
    <div className={`aviso ${resposta.status}`} role="alert">
      <strong>{titulo}</strong>
      <ul>
        {falhas.map((s) => (
          <li key={s.servico}>
            <b>{s.farmacia}</b>: {ROTULO_SITUACAO[s.situacao]}
            {s.tentativas > 0 &&
              ` após ${plural(s.tentativas, 'tentativa', 'tentativas')} (${tempo(s.tempo_ms)})`}
            {s.erro && s.situacao !== 'circuito_aberto' && <small> — {s.erro}</small>}
          </li>
        ))}
      </ul>
      <p className="nota">
        Os preços abaixo vêm só das farmácias que responderam; as demais podem ter ofertas melhores.
      </p>
    </div>
  );
}
