import { DEPARTAMENTOS } from '../catalogo';
import type { Navegar } from '../navegacao';
import type { RespostaServicos } from '../tipos';
import type { Leitura } from '../usePolling';
import { Icone, Logo } from './Icone';

const FARMACIAS_PADRAO = ['Pague Menos', 'Extrafarma', 'Drogarias Pacheco', 'Drogaria Venancio'];

export function Rodape({ navegar, servicos }: { navegar: Navegar; servicos: Leitura<RespostaServicos> }) {
  const farmacias = servicos.dados?.servicos.map((s) => s.farmacia) ?? FARMACIAS_PADRAO;
  return (
    <footer className="rodape">
      <div className="largura">
        <section className="faixa-ajuda">
          <div>
            <h2>Alguma farmácia não respondeu?</h2>
            <p>
              Veja a situação de cada serviço, o estado do circuito e simule falhas para ver o sistema
              continuar respondendo com as farmácias que restaram.
            </p>
            <button type="button" className="botao-claro" onClick={() => navegar({ tipo: 'servicos' })}>
              Ver situação das farmácias
            </button>
          </div>
          <span className="faixa-ajuda-icone" aria-hidden="true">
            <Icone nome="escudo" tamanho={96} />
          </span>
        </section>

        <div className="cartoes-atalho">
          <button type="button" onClick={() => navegar({ tipo: 'registros' })}>
            <Icone nome="lista" tamanho={28} />
            <span>
              <b>Registros de falhas</b>
              <small>Consultas, novas tentativas e mudanças do circuito</small>
            </span>
            <Icone nome="externo" tamanho={14} />
          </button>
          <button type="button" onClick={() => navegar({ tipo: 'servicos' })}>
            <Icone nome="loja" tamanho={28} />
            <span>
              <b>Farmácias consultadas</b>
              <small>Disponibilidade medida ao vivo</small>
            </span>
            <Icone nome="externo" tamanho={14} />
          </button>
        </div>

        <div className="colunas-rodape">
          <div>
            <h3>Como funciona</h3>
            <ul>
              <li>Consulta às farmácias em paralelo</li>
              <li>Tempo limite e novas tentativas</li>
              <li>Circuit Breaker por farmácia</li>
              <li>Ofertas unidas pelo código de barras</li>
            </ul>
          </div>
          <div>
            <h3>Farmácias</h3>
            <ul>
              {farmacias.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
          <div>
            <h3>Departamentos</h3>
            <ul>
              {DEPARTAMENTOS.slice(0, 6).map((d) => (
                <li key={d.termo}>
                  <button type="button" className="link" onClick={() => navegar({ tipo: 'busca', termo: d.termo })}>
                    {d.rotulo}
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3>O projeto</h3>
            <ul>
              <li>Trabalho 2 · Sistemas Distribuídos · 2026</li>
              <li>Frontend React · Backend FastAPI</li>
              <li>Serviços REST/JSON em dois servidores</li>
            </ul>
          </div>
        </div>

        <div className="rodape-base">
          <Logo />
          <p>
            Projeto acadêmico, sem vínculo com as farmácias citadas. Os preços são coletados dos sites das
            lojas e podem ter mudado desde a última coleta: confira na loja antes de comprar.
          </p>
        </div>
      </div>
      <button
        type="button"
        className="voltar-topo"
        aria-label="Voltar ao topo"
        onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
      >
        <Icone nome="cima" />
      </button>
    </footer>
  );
}
