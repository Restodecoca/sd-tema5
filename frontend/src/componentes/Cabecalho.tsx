import { useEffect, useState, type FormEvent } from 'react';
import { DEPARTAMENTOS } from '../catalogo';
import type { Navegar, Tela } from '../navegacao';
import type { RespostaServicos } from '../tipos';
import type { Leitura } from '../usePolling';
import { Icone, Logo } from './Icone';

/** Campo de busca do topo. ``termo`` acompanha a busca aberta (link, voltar, departamento). */
export function CampoBusca({ termo, aoBuscar }: { termo: string; aoBuscar: (termo: string) => void }) {
  const [texto, setTexto] = useState(termo);
  useEffect(() => setTexto(termo), [termo]);

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    const nome = texto.trim();
    if (nome) aoBuscar(nome);
  }

  return (
    <form className="campo-busca" role="search" onSubmit={enviar}>
      <label htmlFor="termo" className="so-leitor">
        Produto
      </label>
      <button type="submit" aria-label="Comparar preços" disabled={!texto.trim()}>
        <Icone nome="lupa" />
      </button>
      <input
        id="termo"
        type="search"
        value={texto}
        maxLength={200}
        placeholder="O que você procura? Ex.: dorflex, dipirona 500mg"
        autoComplete="off"
        onChange={(e) => setTexto(e.target.value)}
      />
    </form>
  );
}

/** Quantas farmacias estao com o circuito fechado (recebendo consultas normalmente). */
function SituacaoResumida({ leitura }: { leitura: Leitura<RespostaServicos> }) {
  if (!leitura.dados) {
    return <small className={leitura.erro ? 'texto-erro' : undefined}>{leitura.erro ? 'backend sem resposta' : 'conectando…'}</small>;
  }
  const todos = leitura.dados.servicos;
  const no_ar = todos.filter((s) => s.circuito === 'fechado').length;
  const classe = leitura.erro || no_ar === 0 ? 'texto-erro' : no_ar < todos.length ? 'texto-alerta' : 'texto-ok';
  return (
    <small className={classe}>
      <span className="ponto" aria-hidden="true" />
      {leitura.erro ? 'backend sem resposta' : `${no_ar} de ${todos.length} no ar`}
    </small>
  );
}

interface Props {
  tela: Tela;
  navegar: Navegar;
  servicos: Leitura<RespostaServicos>;
}

export function Cabecalho({ tela, navegar, servicos }: Props) {
  const termo = tela.tipo === 'busca' ? tela.termo : '';
  const buscarTermo = (t: string) => navegar({ tipo: 'busca', termo: t });

  return (
    <header className="cabecalho">
      <div className="faixa-topo">
        <div className="largura">
          <span>Compare preços em 4 farmácias de uma só vez</span>
          <nav aria-label="Atalhos">
            <button type="button" onClick={() => navegar({ tipo: 'servicos' })}>
              <Icone nome="servidor" tamanho={14} /> Situação das farmácias
            </button>
            <button type="button" onClick={() => navegar({ tipo: 'registros' })}>
              <Icone nome="lista" tamanho={14} /> Registros de falhas
            </button>
            <button type="button" onClick={() => navegar({ tipo: 'inicio' })}>
              <Icone nome="ajuda" tamanho={14} /> Como funciona
            </button>
          </nav>
        </div>
      </div>

      <div className="largura barra-principal">
        <a
          href="/"
          className="link-logo"
          aria-label="Página inicial"
          onClick={(e) => {
            e.preventDefault();
            navegar({ tipo: 'inicio' });
          }}
        >
          <Logo />
        </a>
        <CampoBusca termo={termo} aoBuscar={buscarTermo} />
        <button
          type="button"
          className={tela.tipo === 'servicos' ? 'atalho ativo' : 'atalho'}
          onClick={() => navegar({ tipo: 'servicos' })}
        >
          <Icone nome="servidor" tamanho={24} />
          <span>
            Farmácias
            <SituacaoResumida leitura={servicos} />
          </span>
        </button>
        <button
          type="button"
          className={tela.tipo === 'registros' ? 'atalho ativo' : 'atalho'}
          onClick={() => navegar({ tipo: 'registros' })}
        >
          <Icone nome="lista" tamanho={24} />
          <span>
            Registros
            <small>consultas e falhas</small>
          </span>
        </button>
      </div>

      <nav className="menu" aria-label="Departamentos">
        <ul className="largura">
          <li>
            <button
              type="button"
              className={tela.tipo === 'inicio' ? 'ativo' : undefined}
              aria-current={tela.tipo === 'inicio' ? 'page' : undefined}
              onClick={() => navegar({ tipo: 'inicio' })}
            >
              Ofertas
            </button>
          </li>
          {DEPARTAMENTOS.map((d) => {
            const ativo = termo.toLowerCase() === d.termo;
            return (
              <li key={d.termo}>
                <button
                  type="button"
                  className={ativo ? 'ativo' : undefined}
                  aria-current={ativo ? 'page' : undefined}
                  onClick={() => buscarTermo(d.termo)}
                >
                  {d.rotulo}
                </button>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
