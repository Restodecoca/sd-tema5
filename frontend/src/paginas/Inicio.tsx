import { DEPARTAMENTOS, DESTAQUES, PRATELEIRAS } from '../catalogo';
import { Carrossel } from '../componentes/Carrossel';
import { Icone, type NomeIcone } from '../componentes/Icone';
import { Prateleira } from '../componentes/Prateleira';
import { TituloSecao } from '../componentes/TituloSecao';
import type { Navegar } from '../navegacao';

const VANTAGENS: { icone: NomeIcone; titulo: string; texto: string }[] = [
  { icone: 'paralelo', titulo: 'Consulta em paralelo', texto: '4 farmácias ao mesmo tempo' },
  { icone: 'escudo', titulo: 'Tolerante a falhas', texto: 'Uma loja fora não para a busca' },
  { icone: 'etiqueta', titulo: 'Menor preço em destaque', texto: 'E quanto você economiza' },
  { icone: 'relogio', titulo: 'Preços coletados', texto: 'Direto dos sites das lojas' },
];

export function Inicio({ navegar }: { navegar: Navegar }) {
  const buscarTermo = (termo: string) => navegar({ tipo: 'busca', termo });

  return (
    <>
      <div className="faixa-azul">
        <div className="largura destaques">
          {DESTAQUES.map((d) => (
            <button
              key={d.termo}
              type="button"
              className="destaque"
              style={{ background: d.fundo }}
              onClick={() => buscarTermo(d.termo)}
            >
              <span className="destaque-chamada">{d.chamada}</span>
              <span className="destaque-titulo">{d.titulo}</span>
              <span className="destaque-texto">Compare em 4 farmácias</span>
              <span className="destaque-arte" aria-hidden="true">
                <Icone nome={d.icone} tamanho={130} />
              </span>
              <span className="destaque-botao">Ver preços</span>
            </button>
          ))}
        </div>
      </div>

      <div className="largura">
        <ul className="vantagens">
          {VANTAGENS.map((v) => (
            <li key={v.titulo}>
              <Icone nome={v.icone} tamanho={28} />
              <span>
                <b>{v.titulo}</b>
                <small>{v.texto}</small>
              </span>
            </li>
          ))}
        </ul>

        <section className="banner" aria-label="Compare antes de comprar">
          <div className="banner-texto">
            <p className="banner-chamada">Compare antes de comprar</p>
            <p className="banner-titulo">
              O mesmo remédio,
              <br />
              <b>preços diferentes</b>
            </p>
          </div>
          <div className="banner-numero">
            <b>4</b>
            <span>
              farmácias
              <br />
              numa só busca
            </span>
          </div>
          <button type="button" className="botao-marca" onClick={() => buscarTermo('dorflex')}>
            Comparar Dorflex
          </button>
        </section>

        <section className="secao" aria-label="Por departamento">
          <TituloSecao chamada="Navegue" titulo="Por Departamento" />
          <Carrossel rotulo="Departamentos">
            {DEPARTAMENTOS.map((d) => (
              <div role="listitem" key={d.termo}>
                <button type="button" className="departamento" onClick={() => buscarTermo(d.termo)}>
                  <span className="departamento-arte" style={{ background: d.cor }}>
                    <Icone nome={d.icone} tamanho={56} />
                  </span>
                  <span className="departamento-rotulo">{d.rotulo}</span>
                </button>
              </div>
            ))}
          </Carrossel>
        </section>

        {PRATELEIRAS.map((p) => (
          <Prateleira key={p.termo} {...p} aoVerTodos={buscarTermo} />
        ))}
      </div>
    </>
  );
}
