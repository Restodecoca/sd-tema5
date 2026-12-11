import { useEffect, useRef, useState, type FormEvent } from 'react';
import { buscar, ErroApi } from '../api';
import { AvisoFalhas } from '../componentes/AvisoFalhas';
import { CartaoProduto } from '../componentes/CartaoProduto';
import { ResumoServicos } from '../componentes/ResumoServicos';
import { plural, tempo } from '../formatar';
import type { RespostaBusca } from '../tipos';

type Estado =
  | { tipo: 'ocioso' }
  | { tipo: 'carregando'; termo: string }
  | { tipo: 'erro'; mensagem: string }
  | { tipo: 'ok'; resposta: RespostaBusca };

export function Busca() {
  const [termo, setTermo] = useState('');
  const [estado, setEstado] = useState<Estado>({ tipo: 'ocioso' });
  const anterior = useRef<AbortController | null>(null);

  async function pesquisar(nome: string) {
    anterior.current?.abort();
    const controle = new AbortController();
    anterior.current = controle;
    setEstado({ tipo: 'carregando', termo: nome });
    try {
      const resposta = await buscar(nome, controle.signal);
      setEstado({ tipo: 'ok', resposta });
    } catch (erro) {
      if (controle.signal.aborted) return;
      const mensagem = erro instanceof ErroApi ? erro.message : 'Erro inesperado na busca.';
      setEstado({ tipo: 'erro', mensagem });
    }
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    const nome = termo.trim();
    if (!nome) return;
    // O termo vai para a URL: da para recarregar a pagina ou mandar o link de uma busca.
    const url = new URL(window.location.href);
    url.searchParams.set('q', nome);
    window.history.replaceState(null, '', url);
    void pesquisar(nome);
  }

  useEffect(() => {
    const inicial = new URLSearchParams(window.location.search).get('q')?.trim();
    if (inicial) {
      setTermo(inicial);
      void pesquisar(inicial);
    }
    return () => anterior.current?.abort();
    // So na montagem: depois disso quem dispara a busca e o formulario.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <>
      <form className="busca" role="search" onSubmit={enviar}>
        <label htmlFor="termo">Produto</label>
        <input
          id="termo"
          type="search"
          value={termo}
          maxLength={200}
          placeholder="Ex.: dorflex 36, dipirona 500mg, losartana 50mg"
          autoComplete="off"
          onChange={(e) => setTermo(e.target.value)}
        />
        <button type="submit" disabled={!termo.trim() || estado.tipo === 'carregando'}>
          Comparar preços
        </button>
      </form>

      <div aria-live="polite">
        {estado.tipo === 'ocioso' && (
          <p className="vazio">Digite o nome de um medicamento para comparar os preços.</p>
        )}
        {estado.tipo === 'carregando' && (
          <p className="carregando">Consultando as farmácias para “{estado.termo}”…</p>
        )}
        {estado.tipo === 'erro' && (
          <div className="aviso indisponivel" role="alert">
            <strong>Não foi possível concluir a busca.</strong>
            <p>{estado.mensagem}</p>
          </div>
        )}
        {estado.tipo === 'ok' && <Resultado resposta={estado.resposta} />}
      </div>
    </>
  );
}

function Resultado({ resposta }: { resposta: RespostaBusca }) {
  const respondeu = resposta.servicos.filter((s) => s.status === 'sucesso').length;
  return (
    <>
      <AvisoFalhas resposta={resposta} />
      <p className="sumario">
        {plural(resposta.total, 'produto encontrado', 'produtos encontrados')} para “
        {resposta.consulta}” · {respondeu} de {resposta.servicos.length} farmácias ·{' '}
        {tempo(resposta.tempo_ms)}
      </p>
      <ResumoServicos servicos={resposta.servicos} />
      {resposta.total === 0 && respondeu > 0 && (
        <p className="vazio">
          Nenhum produto encontrado. Tente outro nome ou menos palavras.
        </p>
      )}
      <div className="produtos">
        {resposta.produtos.map((p) => (
          <CartaoProduto key={p.gtin ?? `${p.ofertas[0]?.servico}:${p.ofertas[0]?.sku}`} produto={p} />
        ))}
      </div>
    </>
  );
}
