import { describe, it, expect, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import MisCalificaciones from './MisCalificaciones';

vi.mock('../../context/AuthContext', () => ({
  useAuth: () => ({ user: { id: 161, rol: 'alumno', nombre: 'Ana' } }),
}));

vi.mock('../../api/calificaciones', () => ({
  getCalificacionesByAlumno: vi.fn(async () => ({
    total: 2,
    calificaciones: [
      { id: 1, materia_id: 1, calificacion_final: 9, materia: { id: 1, nombre: 'Mock A', codigo: 'A' } },
      { id: 2, materia_id: 2, calificacion_final: 7, materia: { id: 2, nombre: 'Mock B', codigo: 'B' } },
    ],
    materias: [
      { id: 1, nombre: 'Mock A', codigo: 'A' },
      { id: 2, nombre: 'Mock B', codigo: 'B' },
    ],
  })),
}));

vi.mock('../../api/materias', () => ({
  getMaterias: vi.fn(async () => ({ materias: [] })),
}));

describe('MisCalificaciones con envelope de API', () => {
  it('muestra las materias y el promedio del envelope', async () => {
    render(<MisCalificaciones />);
    await waitFor(() => expect(screen.queryByText('0')).toBeNull());
    expect(screen.getByText('Mock A')).toBeTruthy();
    expect(screen.getByText('Mock B')).toBeTruthy();
    expect(screen.getByText('8.0')).toBeTruthy();
  });
});
