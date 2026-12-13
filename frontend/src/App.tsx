import { useCallback, useEffect, useState } from 'react';
import { listarServicos } from './api';
import { Cabecalho } from './componentes/Cabecalho';
import { Rodape } from './componentes/Rodape';
import { TituloSecao } from './componentes/TituloSecao';
import { telaDaUrl, urlDaTela, type Tela } from './navegacao';
import { Busca } from './paginas/Busca';
import { Inicio } from './paginas/Inicio';
import { Registros } from './paginas/Registros';
import { Servicos } from './paginas/Servicos';
import { usePolling } from './usePolling';

export function App() {
  const [tela, setTela] = useState<Tela>(() => telaDaUrl());
  const servicos = usePolling(listarServicos, 2000);

  useEffect(() => {
    const voltar = () => setTela(telaDaUrl());
    window.addEventListener('popstate', voltar);
    return () => window.removeEventListener('popstate', voltar);
  }, []);

  const navegar = useCallback((nova: Tela) => {
    window.history.pushState(null, '', urlDaTela(nova));
    setTela(nova);
    window.scrollTo({ top: 0 });
  }, []);

  return (
    <div className="site">
      <Cabecalho tela={tela} navegar={navegar} servicos={servicos} />
      <main>
        {tela.tipo === 'inicio' && <Inicio navegar={navegar} />}
        {tela.tipo === 'busca' && <Busca key={tela.termo} termo={tela.termo} navegar={navegar} />}
        {/* As telas tecnicas ficam montadas: o filtro e o token digitados nao se perdem. */}
        <section className="largura pagina-tecnica" hidden={tela.tipo !== 'servicos'}>
          <TituloSecao chamada="Tolerância a falhas" titulo="Situação das farmácias" nivel={1} />
          <Servicos leitura={servicos} ativo={tela.tipo === 'servicos'} />
        </section>
        <section className="largura pagina-tecnica" hidden={tela.tipo !== 'registros'}>
          <TituloSecao chamada="Histórico" titulo="Registros de consultas e falhas" nivel={1} />
          <Registros leitura={servicos} ativo={tela.tipo === 'registros'} />
        </section>
      </main>
      <Rodape navegar={navegar} servicos={servicos} />
    </div>
  );
}
