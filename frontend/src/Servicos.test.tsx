import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { responderJson } from './apoio';
import { Servicos } from './paginas/Servicos';
import type { EstadoServico, FalhaSimulada, RespostaServicos } from './tipos';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

function estado(id: string): EstadoServico {
  return {
    servico: id, farmacia: `Loja ${id.toUpperCase()}`, url: `http://${id}:9200`, circuito: 'fechado',
    falhas_seguidas: 0, nova_tentativa_em_s: null, consultas: 4, sucessos: 4, falhas: 0, timeouts: 0,
    novas_tentativas: 0, bloqueadas_pelo_circuito: 0, disponibilidade_pct: 100, tempo_medio_ms: 12,
    ultima_situacao: 'sucesso', ultima_em: null,
  };
}

const SERVICOS: RespostaServicos = {
  politica: { timeout_s: 2, tentativas: 3, intervalo_s: 0.2, limite_falhas: 5, tempo_aberto_s: 15 },
  servicos: [estado('a'), estado('b')],
};

const NORMAL: FalhaSimulada = { modo: 'normal', atraso_ms: 0, falhas_restantes: 0, expira_em_s: null };
const ATRASO: FalhaSimulada = { modo: 'atraso', atraso_ms: 3000, falhas_restantes: 0, expira_em_s: 20 };

/** Backend falso: guarda a falha de cada loja e devolve o que foi configurado. */
function backend(inicial: Record<string, FalhaSimulada>, codigo = 200) {
  const falhas = { ...inicial };
  return vi.fn((url: string, init?: RequestInit) => {
    const id = /servicos\/(\w+)\/falhas/.exec(url)?.[1] ?? '';
    if (codigo !== 200) return Promise.resolve(responderJson({ status: 'erro', erro: 'token de administracao ausente ou incorreto' }, codigo));
    if (init?.method === 'PUT') {
      const pedido = JSON.parse(String(init.body)) as { modo: FalhaSimulada['modo']; atraso_ms?: number };
      falhas[id] = { modo: pedido.modo, atraso_ms: pedido.atraso_ms ?? 0, falhas_restantes: 0, expira_em_s: null };
    }
    return Promise.resolve(responderJson({ status: 'sucesso', falha: falhas[id] }));
  });
}

function montar() {
  return render(<Servicos leitura={{ dados: SERVICOS, erro: null }} ativo />);
}

describe('Situação das farmácias', () => {
  it('mostra no resumo e no cartão qual falha está ativa e quando acaba', async () => {
    vi.stubGlobal('fetch', backend({ a: NORMAL, b: ATRASO }));
    montar();

    const resumo = screen.getByRole('region', { name: 'Falhas ativas agora' });
    await within(resumo).findByText('atraso de 3,0 s');
    const cartaoB = screen.getByRole('article', { name: 'Loja B' });
    expect(within(cartaoB).getByText('Falha ativa: atraso de 3,0 s')).toBeTruthy();
    expect(within(cartaoB).getByText(/volta ao normal em 20 s/)).toBeTruthy();
    expect(within(screen.getByRole('article', { name: 'Loja A' })).getByText('Sem falha simulada')).toBeTruthy();
    expect(within(resumo).getByRole('button', { name: 'Restaurar todas' })).toBeTruthy();
  });

  it('aplica um cenário com um clique, confirma e registra na linha do tempo', async () => {
    const fetch = backend({ a: NORMAL, b: NORMAL });
    vi.stubGlobal('fetch', fetch);
    montar();
    const cartaoA = screen.getByRole('article', { name: 'Loja A' });
    await within(cartaoA).findByText('Sem falha simulada');

    fireEvent.click(within(cartaoA).getByRole('button', { name: /Fora do ar/ }));

    expect(await within(cartaoA).findByText('Ativado: fora do ar (erro 503).')).toBeTruthy();
    const put = fetch.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ modo: 'indisponivel' });
    const linha = screen.getByRole('region', { name: 'O que mudou' });
    expect(within(linha).getByText('Loja A: fora do ar (erro 503)')).toBeTruthy();
    await within(cartaoA).findByText('Falha ativa: fora do ar (erro 503)');
    expect(within(cartaoA).getByText('Trocar por outra falha')).toBeTruthy();
  });

  it('explica o efeito esperado antes de aplicar', async () => {
    vi.stubGlobal('fetch', backend({ a: NORMAL, b: NORMAL }));
    montar();
    const cartaoA = screen.getByRole('article', { name: 'Loja A' });
    fireEvent.click(within(cartaoA).getByText('Personalizar'));
    expect(within(cartaoA).getByText(/Passa do timeout de 2,0 s/)).toBeTruthy();
    fireEvent.change(within(cartaoA).getByLabelText('Atraso (ms)'), { target: { value: '1000' } });
    expect(within(cartaoA).getByText(/Fica abaixo do timeout/)).toBeTruthy();
  });

  it('avisa quando o token é recusado', async () => {
    vi.stubGlobal('fetch', backend({}, 401));
    montar();
    await waitFor(() => expect(screen.getByText('Token recusado pelo backend.')).toBeTruthy());
  });
});
