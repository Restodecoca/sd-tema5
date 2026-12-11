import { describe, expect, it } from 'vitest';
import { linkSeguro, plural, reais, tempo } from './formatar';

describe('formatar', () => {
  it('formata moeda e ausencia de preco', () => {
    expect(reais(19.95).replace(/\s/g, ' ')).toBe('R$ 19,95');
    expect(reais(null)).toBe('—');
  });

  it('formata tempos em ms ou s', () => {
    expect(tempo(4.7)).toBe('5 ms');
    expect(tempo(6606)).toBe('6,6 s');
  });

  it('so aceita links http e https', () => {
    expect(linkSeguro('https://loja.com.br/p')).toBe('https://loja.com.br/p');
    expect(linkSeguro('javascript:alert(1)')).toBeNull();
    expect(linkSeguro('nao e url')).toBeNull();
  });

  it('flexiona o plural', () => {
    expect(plural(1, 'produto', 'produtos')).toBe('1 produto');
    expect(plural(2, 'produto', 'produtos')).toBe('2 produtos');
  });
});
