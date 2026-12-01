/**
 * Normaliza respuestas de la API que pueden llegar como array directo (legacy)
 * o como objeto envelope { [key]: [...] }.
 *
 * Un envelope inesperado ({error}, cambio de clave, etc.) se convierte en []
 * pero queda registrado: nunca degradamos silenciosamente un fallo a "sin datos".
 */
export function unwrapList(payload, key) {
  if (Array.isArray(payload)) return payload;
  if (payload && typeof payload === 'object' && Array.isArray(payload[key])) {
    return payload[key];
  }
  if (payload && typeof payload === 'object' && (payload.error || key in payload)) {
    console.warn('[apiResponse] payload inesperado', { key, payload });
  }
  return [];
}
