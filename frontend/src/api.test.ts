import { afterEach, describe, expect, it, vi } from 'vitest';
import { BUSCA_PARCIAL, responderJson } from './apoio';
import { buscar, definirFalha, ErroApi } from './api';

afterEach(() => vi.unstubAllGlobals());

describe('api', () => {
  it('aceita o 503 que traz o corpo da busca (todas as farmacias fora)', async () => {
    const corpo = { ...BUSCA_PARCIAL, status: 'indisponivel' };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responderJson(corpo, 503)));
    expect((await buscar('dorflex')).status).toBe('indisponivel');
  });

  it('usa a mensagem de erro do backend', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(responderJson({ status: 'erro', erro: 'nome: campo obrigatório' }, 422)),
    );
    await expect(buscar('x')).rejects.toMatchObject({ message: 'nome: campo obrigatório', codigo: 422 });
  });

  it('explica quando o proxy responde com algo que nao e JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>Bad Gateway</html>', { status: 502 })));
    await expect(buscar('x')).rejects.toThrow(/HTTP 502/);
  });

  it('avisa quando o backend esta fora do ar', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed to fetch')));
    await expect(buscar('x')).rejects.toBeInstanceOf(ErroApi);
  });

  it('envia o token de administracao ao definir uma falha', async () => {
    const fetchFalso = vi.fn().mockResolvedValue(
      responderJson({ falha: { modo: 'atraso', atraso_ms: 800, falhas_restantes: 0, expira_em_s: null } }),
    );
    vi.stubGlobal('fetch', fetchFalso);
    await definirFalha('venancio', { modo: 'atraso', atraso_ms: 800 }, 'segredo');
    const [url, init] = fetchFalso.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/servicos/venancio/falhas');
    expect(init.method).toBe('PUT');
    expect(init.body).toBe('{"modo":"atraso","atraso_ms":800}');
    expect((init.headers as Record<string, string>)['X-Admin-Token']).toBe('segredo');
  });
});
