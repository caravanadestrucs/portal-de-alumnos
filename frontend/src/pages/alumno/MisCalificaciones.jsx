import { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import Card from '../../components/ui/Card';
import Badge from '../../components/ui/Badge';
import { getCalificacionesByAlumno } from '../../api/calificaciones';
import { getMaterias } from '../../api/materias';
import { BookOpen, TrendingUp, Map as MapIcon } from 'lucide-react';
import { TableSkeleton } from '../../components/ui/Skeleton';
import { getGradeClass, getEffectiveGrade } from '../../utils/grades';
import { unwrapList } from '../../utils/apiResponse';
import CurriculumGraph from '../../components/curriculum/CurriculumGraph';

export default function MisCalificaciones() {
  const { user } = useAuth();
  const [calificaciones, setCalificaciones] = useState([]);
  const [materias, setMaterias] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadCalificaciones = async () => {
      if (!user || !user.id) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const calData = await getCalificacionesByAlumno(user.id).catch(() => []);
        const calificaciones = unwrapList(calData, 'calificaciones');
        setCalificaciones(calificaciones);

        // El backend ya devuelve las materias de la carrera del alumno en el
        // mismo envelope; usarlas evita pedir el catálogo global completo.
        const materiasDelEnvelope = unwrapList(calData, 'materias');
        if (materiasDelEnvelope.length > 0) {
          setMaterias(materiasDelEnvelope);
        } else {
          const matData = await getMaterias().catch(() => []);
          setMaterias(unwrapList(matData, 'materias'));
        }
      } catch (error) {
        console.error('Error loading calificaciones:', error);
        setCalificaciones([]);
      } finally {
        setLoading(false);
      }
    };

    loadCalificaciones();
  }, [user]);

  // Obtener la calificación final (Extra tiene prioridad sobre Final)
  const getCalificacionFinal = (cal) => {
    if (cal.extra_2 && cal.extra_2 > 0) return cal.extra_2;
    if (cal.extra_1 && cal.extra_1 > 0) return cal.extra_1;
    return cal.calificacion_final;
  };

  const getEstado = (cal) => {
    const eff = getEffectiveGrade(cal);
    const final = eff.value;
    if (final == null || final === '' || Number(final) === 0 || isNaN(Number(final))) {
      return { text: 'Sin calificar', variant: 'default' };
    }
    return Number(final) >= 8
      ? { text: 'Aprobado', variant: 'success' }
      : { text: 'Reprobado', variant: 'danger' };
  };

  // Calculate stats — fix NaN: filtrar solo calificadas >0 y evitar división por 0
  const totalMaterias = materias.length || calificaciones.length;
  const filtered = calificaciones.filter(c => {
    const eff = getEffectiveGrade(c);
    return eff.value != null && eff.value !== "" && Number(eff.value) > 0;
  });
  const promedio = filtered.length
    ? (filtered.reduce((s, c) => s + Number(getEffectiveGrade(c).value), 0) / filtered.length).toFixed(2)
    : "-";

  // Build graph data: merge materias + calificaciones → estado coloreado
  const graphMaterias = (() => {
    if (!materias.length) return [];
    // index calificaciones by materia id
    const calByMateria = new Map();
    for (const cal of calificaciones) {
      const mid = cal.materia?.id ?? cal.materia_id ?? cal.id;
      if (mid != null) calByMateria.set(Number(mid), cal);
    }
    return materias.map((m) => {
      const cal = calByMateria.get(Number(m.id));
      if (!cal) return { ...m, estado: 'pendiente' };
      const eff = getEffectiveGrade(cal);
      if (eff.value == null || eff.value === '' || Number(eff.value) === 0 || isNaN(Number(eff.value))) {
        // has cal record but no grade → cursando/regular
        return { ...m, estado: 'cursando', nota: eff.value };
      }
      const num = Number(eff.value);
      if (num >= 8) return { ...m, estado: 'aprobado', nota: eff.value };
      return { ...m, estado: 'reprobado', nota: eff.value };
    });
  })();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-800">Mis Calificaciones</h1>
        <p className="text-gray-500 mt-1">
          Historial académico - Escala 0-10 (mínimo 8 para aprobar)
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="text-center">
          <BookOpen size={28} className="mx-auto text-primary-500 mb-2" />
          <p className="text-sm text-gray-500">Total Materias</p>
          <p className="text-2xl font-bold text-gray-800">{totalMaterias}</p>
        </Card>
        <Card className="text-center">
          <TrendingUp size={28} className="mx-auto text-accent-500 mb-2" />
          <p className="text-sm text-gray-500">Promedio</p>
          <p className={`text-2xl font-bold ${promedio !== "-" ? getGradeClass(promedio) : 'text-gray-400'}`}>
            {promedio !== "-" ? Number(promedio).toFixed(1) : '-'}
          </p>
        </Card>
        <Card className="text-center">
          <TrendingUp size={28} className="mx-auto text-green-500 mb-2" />
          <p className="text-sm text-gray-500">Aprobadas</p>
          <p className="text-2xl font-bold text-green-600">
            {calificaciones.filter(c => getCalificacionFinal(c) >= 8).length}
          </p>
        </Card>
      </div>

      {/* Curriculum Graph — avance coloreado */}
      {graphMaterias.length > 0 && (
        <Card>
          <div className="flex items-center gap-2 mb-4">
            <MapIcon size={20} className="text-primary-600" />
            <h2 className="text-xl font-bold text-gray-800">Mapa Curricular</h2>
            <span className="text-xs text-gray-400 ml-2">{graphMaterias.length} {graphMaterias.length === 1 ? 'materia' : 'materias'} · 9 cuatrimestres</span>
          </div>
          <CurriculumGraph materias={graphMaterias} onMateriaClick={() => {}} />
        </Card>
      )}

      {/* Calificaciones Table */}
      <Card>
        <h2 className="text-xl font-bold text-gray-800 mb-4">Detalle por Materia</h2>
        
        {loading ? (
          <TableSkeleton rows={5} columns={10} />
        ) : calificaciones.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            No tienes calificaciones registradas
          </div>
        ) : (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Detalle de calificaciones por materia">
            <table className="w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left py-3 px-4 font-semibold text-gray-700">Materia</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">A1</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">A2</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">A3</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">A4</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">A5</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">P1</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">P2</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">Calif. Final</th>
                  <th className="text-center py-3 px-2 font-semibold text-gray-700">Estado</th>
                </tr>
              </thead>
              <tbody>
                {calificaciones.map((cal) => {
                  const effective = getEffectiveGrade(cal);
                  const estado = getEstado(cal);
                  return (
                    <tr key={cal.id} className="border-b border-gray-100 hover:bg-gray-50">
                      <td className="py-3 px-4">
                        <span className="font-medium text-gray-800">
                          {cal.materia?.nombre || 'Materia'}
                        </span>
                        <span className="text-gray-400 text-sm ml-2">
                          ({cal.materia?.codigo})
                        </span>
                      </td>
                      {[1, 2, 3, 4, 5].map((n) => (
                        <td key={n} className="text-center py-3 px-2">
                          <span className={cal[`asistencia_${n}`] === 1 ? 'text-green-600' : 'text-gray-300'}>
                            {cal[`asistencia_${n}`] === 1 ? '✓' : '✗'}
                          </span>
                        </td>
                      ))}
                      <td className={`text-center py-3 px-2 ${getGradeClass(cal.practica_1)}`}>
                        {cal.practica_1 || '-'}
                      </td>
                      <td className={`text-center py-3 px-2 ${getGradeClass(cal.practica_2)}`}>
                        {cal.practica_2 || '-'}
                      </td>
                      <td className={`text-center py-3 px-2 font-bold ${getGradeClass(effective.value)}`}>
                        {effective.value != null && effective.value !== "" && Number(effective.value) !== 0 ? (
                          <span>
                            {effective.value} <small className="text-xs opacity-70 font-normal">({effective.source})</small>
                          </span>
                        ) : '-'}
                      </td>
                      <td className="text-center py-3 px-2">
                        <Badge variant={estado.variant}>
                          {estado.text}
                        </Badge>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}