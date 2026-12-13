import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BUSCA_PARCIAL, responderJson, servico } from './apoio';
import { App } from './App';
import { CampoBusca } from './componentes/Cabecalho';
import { limparVitrine } from './componentes/Prateleira';
import { Busca } from './paginas/Busca';
import type { RespostaBusca } from './tipos';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  limparVitrine();
  window.history.replaceState(null, '', '/');
});

const COMPARADA: RespostaBusca = {
  ...BUSCA_PARCIAL,
  status: 'completo',
  servicos: [servico('a'), servico('b')],
  produtos: [
    {
      gtin: '7891058017507',
      nome: 'Dorflex 36 Comprimidos',
      marca: 'Dorflex',
      imagem: 'https://a.exemplo.com.br/foto.jpg',
      menor_preco: 15,
      economia: 5,
      ofertas: [
        { ...BUSCA_PARCIAL.produtos[0]!.ofertas[0]!, preco: 15 },
        { ...BUSCA_PARCIAL.produtos[0]!.ofertas[0]!, servico: 'b', farmacia: 'Loja B', sku: '2', preco: 20 },
      ],
    },
  ],
};

describe('Busca', () => {
  it('mostra o resultado parcial e quem nao respondeu', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(BUSCA_PARCIAL)));
    render(<Busca termo="dorflex" />);

    const aviso = await screen.findByRole('alert');
    expect(aviso.textContent).toContain('Resultado parcial');
    expect(aviso.textContent).toContain('Loja B');
    expect(aviso.textContent).toContain('tempo esgotado após 3 tentativas');
    expect(screen.getByText('Dorflex 36 Comprimidos')).toBeTruthy();
    expect(screen.getByText(/19,95/)).toBeTruthy();
  });

  it('nao mostra aviso quando todas respondem', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(COMPARADA)));
    render(<Busca termo="dorflex" />);
    await screen.findByText('Dorflex 36 Comprimidos');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('risca o preco mais alto e mostra a economia em %', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(COMPARADA)));
    render(<Busca termo="dorflex" />);
    await screen.findByText('Dorflex 36 Comprimidos');
    expect(screen.getByText(/20,00/).tagName).toBe('S');
    expect(screen.getByText('↓ 25%')).toBeTruthy();
    expect(screen.getByText('Economize até 25%')).toBeTruthy();
  });

  it('abre as ofertas de cada farmacia com a mais barata marcada', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(COMPARADA)));
    render(<Busca termo="dorflex" />);
    fireEvent.click(await screen.findByRole('button', { name: /Comparar 2 ofertas/ }));

    const janela = screen.getByRole('dialog');
    const linhas = within(janela).getAllByRole('listitem');
    expect(linhas[0]!.textContent).toContain('Loja A');
    expect(linhas[0]!.textContent).toContain('Menor preço');
    expect(linhas[1]!.textContent).toContain('Loja B');
    expect(within(janela).getAllByRole('link', { name: /Ver na loja/ })).toHaveLength(2);

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('mostra a falha quando o backend esta fora do ar', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed to fetch')));
    render(<Busca termo="dorflex" />);
    const aviso = await screen.findByRole('alert');
    expect(aviso.textContent).toContain('Não foi possível falar com o backend');
  });

  it('nao envia busca em branco', () => {
    const aoBuscar = vi.fn();
    render(<CampoBusca termo="" aoBuscar={aoBuscar} />);
    const botao = screen.getByRole('button', { name: 'Comparar preços' }) as HTMLButtonElement;
    expect(botao.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Produto'), { target: { value: '  dipirona ' } });
    fireEvent.click(botao);
    expect(aoBuscar).toHaveBeenCalledWith('dipirona');
  });
});

describe('App', () => {
  function backendFalso() {
    return vi.fn((url: string) => {
      if (url.startsWith('/api/busca')) return Promise.resolve(responderJson(COMPARADA));
      if (url.startsWith('/api/servicos'))
        return Promise.resolve(responderJson({ politica: {}, servicos: [] }));
      return Promise.resolve(responderJson({ eventos: [], fonte: 'memoria', aviso: null }));
    });
  }

  it('monta a vitrine e leva a busca para a URL', async () => {
    vi.stubGlobal('scrollTo', vi.fn());
    const fetch = backendFalso();
    vi.stubGlobal('fetch', fetch);
    render(<App />);
    expect(screen.getByRole('heading', { name: 'Por Departamento' })).toBeTruthy();
    // Uma busca por prateleira, cada termo uma vez so.
    await screen.findAllByText('Dorflex 36 Comprimidos');
    const buscas = fetch.mock.calls.map(([u]) => u).filter((u) => u.startsWith('/api/busca'));
    expect(new Set(buscas).size).toBe(buscas.length);

    fireEvent.change(screen.getByLabelText('Produto'), { target: { value: 'losartana 50mg' } });
    fireEvent.click(screen.getByRole('button', { name: 'Comparar preços' }));
    expect(await screen.findByRole('heading', { name: '“losartana 50mg”' })).toBeTruthy();
    expect(new URLSearchParams(window.location.search).get('q')).toBe('losartana 50mg');
  });
});
