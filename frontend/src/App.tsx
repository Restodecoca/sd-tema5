import { useState } from 'react';
import { listarServicos } from './api';
import { BarraServicos } from './componentes/BarraServicos';
import { Busca } from './paginas/Busca';
import { Registros } from './paginas/Registros';
import { Servicos } from './paginas/Servicos';
import { usePolling } from './usePolling';

type Aba = 'busca' | 'servicos' | 'registros';

const ABAS: { id: Aba; rotulo: string }[] = [
  { id: 'busca', rotulo: 'Busca' },
  { id: 'servicos', rotulo: 'Serviços e falhas' },
  { id: 'registros', rotulo: 'Registros' },
];

export function App() {
  const [aba, setAba] = useState<Aba>(() => {
    const inicial = window.location.hash.slice(1);
    return ABAS.some((a) => a.id === inicial) ? (inicial as Aba) : 'busca';
  });
  const servicos = usePolling(listarServicos, 2000);

  return (
    <div className="pagina">
      <header className="topo">
        <div>
          <h1>Comparador de preços de farmácias</h1>
          <p className="subtitulo">Quatro farmácias consultadas em paralelo, mesmo quando alguma falha.</p>
        </div>
        <BarraServicos leitura={servicos} />
      </header>

      <nav className="abas" aria-label="Seções">
        {ABAS.map(({ id, rotulo }) => (
          <button
            key={id}
            type="button"
            className={aba === id ? 'aba ativa' : 'aba'}
            aria-current={aba === id ? 'page' : undefined}
            onClick={() => {
              setAba(id);
              window.history.replaceState(null, '', `#${id}`);
            }}
          >
            {rotulo}
          </button>
        ))}
      </nav>

      <main>
        {/* As telas ficam montadas: trocar de aba nao apaga a busca em andamento. */}
        <section hidden={aba !== 'busca'}>
          <Busca />
        </section>
        <section hidden={aba !== 'servicos'}>
          <Servicos leitura={servicos} ativo={aba === 'servicos'} />
        </section>
        <section hidden={aba !== 'registros'}>
          <Registros leitura={servicos} ativo={aba === 'registros'} />
        </section>
      </main>
    </div>
  );
}
