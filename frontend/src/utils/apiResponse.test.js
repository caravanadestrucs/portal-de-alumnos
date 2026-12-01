import { describe, it, expect, vi, afterEach } from 'vitest';
import { unwrapList } from './apiResponse';

afterEach(() => vi.restoreAllMocks());

describe('unwrapList', () => {
  it('retorna el array directo (legacy)', () => {
    expect(unwrapList([1, 2, 3], 'calificaciones')).toEqual([1, 2, 3]);
  });

  it('extrae la clave del envelope', () => {
    expect(unwrapList({ calificaciones: [{ id: 1 }], total: 1 }, 'calificaciones'))
      .toEqual([{ id: 1 }]);
  });

  it('retorna [] para payload ausente o forma desconocida', () => {
    expect(unwrapList(null, 'materias')).toEqual([]);
    expect(unwrapList({ total: 0 }, 'materias')).toEqual([]);
    expect(unwrapList(undefined, 'materias')).toEqual([]);
  });

  it('avisa cuando el envelope trae error en lugar de datos', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    expect(unwrapList({ error: 'boom' }, 'calificaciones')).toEqual([]);
    expect(warn).toHaveBeenCalledOnce();
  });

  it('avisa cuando la clave existe pero no es array', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    expect(unwrapList({ calificaciones: {} }, 'calificaciones')).toEqual([]);
    expect(warn).toHaveBeenCalledOnce();
  });
});
