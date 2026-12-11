import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BUSCA_PARCIAL, responderJson } from './apoio';
import { Busca } from './paginas/Busca';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function pesquisar(termo: string) {
  fireEvent.change(screen.getByLabelText('Produto'), { target: { value: termo } });
  fireEvent.click(screen.getByRole('button', { name: 'Comparar preços' }));
}

describe('Busca', () => {
  it('mostra o resultado parcial e quem nao respondeu', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(BUSCA_PARCIAL)));
    render(<Busca />);
    pesquisar('dorflex');

    const aviso = await screen.findByRole('alert');
    expect(aviso.textContent).toContain('Resultado parcial');
    expect(aviso.textContent).toContain('Loja B');
    expect(aviso.textContent).toContain('tempo esgotado após 3 tentativas');
    expect(screen.getByText('Dorflex 36 Comprimidos')).toBeTruthy();
    expect(screen.getByText('Menor preço')).toBeTruthy();
  });

  it('nao mostra aviso quando todas respondem', async () => {
    const completa = {
      ...BUSCA_PARCIAL,
      status: 'completo',
      servicos: BUSCA_PARCIAL.servicos.map((s) => ({ ...s, status: 'sucesso', situacao: 'sucesso' })),
    };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(completa)));
    render(<Busca />);
    pesquisar('dorflex');
    await screen.findByText('Dorflex 36 Comprimidos');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('mostra a falha quando o backend esta fora do ar', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed to fetch')));
    render(<Busca />);
    pesquisar('dorflex');
    const aviso = await screen.findByRole('alert');
    expect(aviso.textContent).toContain('Não foi possível falar com o backend');
  });

  it('nao envia busca em branco', () => {
    render(<Busca />);
    const botao = screen.getByRole('button', { name: 'Comparar preços' }) as HTMLButtonElement;
    expect(botao.disabled).toBe(true);
  });
});
