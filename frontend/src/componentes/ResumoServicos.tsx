import { ROTULO_SITUACAO, plural, tempo } from '../formatar';
import type { SituacaoServico } from '../tipos';

/** Uma linha por farmacia: se respondeu, quanto demorou e quantos produtos trouxe. */
export function ResumoServicos({ servicos }: { servicos: SituacaoServico[] }) {
  return (
    <ul className="resumo-servicos" aria-label="Resposta de cada farmácia">
      {servicos.map((s) => (
        <li key={s.servico} className={s.status === 'sucesso' ? 'ok' : 'falhou'}>
          <span className="marca" aria-hidden="true">
            {s.status === 'sucesso' ? '✓' : '✕'}
          </span>
          <span>
            <strong>{s.farmacia}</strong>{' '}
            {s.status === 'sucesso'
              ? `${plural(s.total, 'produto', 'produtos')} em ${tempo(s.tempo_ms)}`
              : ROTULO_SITUACAO[s.situacao]}
            {s.tentativas > 1 && s.status === 'sucesso' && ` (${s.tentativas} tentativas)`}
          </span>
        </li>
      ))}
    </ul>
  );
}
