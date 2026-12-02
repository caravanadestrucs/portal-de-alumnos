import { useState, useEffect } from 'react';
import { getGrupos, createGrupo, updateGrupo, deleteGrupo, getIntegrantes, addIntegrante, removeIntegrante } from '../../api/grupos';
import { getCarreras } from '../../api/carreras';
import { getAlumnos } from '../../api/alumnos';
import { getSedes } from '../../api/sedes';
import { useAuth } from '../../context/AuthContext';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Select from '../../components/ui/Select';
import EmptyState from '../../components/ui/EmptyState';
import { TableSkeleton } from '../../components/ui/Skeleton';
import { useToast } from '../../components/ui/Toast';
import ConfirmDialog from '../../components/ui/ConfirmDialog';
import { Plus, Edit, Trash2, Users, UserPlus, UserMinus, Search } from 'lucide-react';

export default function AdminGrupos() {
  const { isGeneralAdmin, sedeId } = useAuth();
  const [grupos, setGrupos] = useState([]);
  const [carreras, setCarreras] = useState([]);
  const [sedes, setSedes] = useState([]);
  const [sedeFilter, setSedeFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [showIntegrantesModal, setShowIntegrantesModal] = useState(false);
  const [modalMode, setModalMode] = useState('create');
  const [selectedGrupo, setSelectedGrupo] = useState(null);
  const [integrantes, setIntegrantes] = useState([]);
  const [formData, setFormData] = useState({
    nombre: '',
    carrera_id: '',
    activo: true,
    sede_id: '',
  });
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [isRemoving, setIsRemoving] = useState(false);
  const toast = useToast();
  const [searchTerm, setSearchTerm] = useState('');
  const [filtroCarrera, setFiltroCarrera] = useState('');
  
  // Para agregar integrantes
  const [alumnos, setAlumnos] = useState([]);
  const [busquedaAlumno, setBusquedaAlumno] = useState('');
  const [resultadosBusqueda, setResultadosBusqueda] = useState([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [integranteSaving, setIntegranteSaving] = useState(false);

  useEffect(() => {
    loadCarreras();
    loadSedes();
  }, []);

  useEffect(() => {
    loadGrupos();
  }, [sedeFilter]);

  const loadSedes = async () => {
    try {
      const data = await getSedes();
      setSedes(data.sedes || []);
    } catch (e) {
      console.error('Error loading sedes:', e);
    }
  };

  // listen to navbar sede switcher
  useEffect(() => {
    const handler = (e) => {
      const v = e.detail;
      if (v === 'all') setSedeFilter('');
      else if (v === '1' || v === '2') setSedeFilter(v);
    };
    window.addEventListener('sede-change', handler);
    const stored = localStorage.getItem('activeSede');
    if (stored && stored !== 'all' && stored) setSedeFilter(stored);
    return () => window.removeEventListener('sede-change', handler);
  }, []);

  // TODO Sprint 3: paginar getGrupos() con server pagination — hoy carga todo sin params y filtra en cliente
  const loadGrupos = async () => {
    setLoading(true);
    try {
      const params = {};
      if (sedeFilter) params.sede_id = sedeFilter;
      const data = await getGrupos(params);
      setGrupos(data || []);
    } catch (error) {
      console.error('Error loading grupos:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadCarreras = async () => {
    try {
      const data = await getCarreras();
      setCarreras(data || []);
    } catch (error) {
      console.error('Error loading carreras:', error);
    }
  };

  const loadIntegrantes = async (grupoId) => {
    try {
      const data = await getIntegrantes(grupoId);
      setIntegrantes(data || []);
    } catch (error) {
      console.error('Error loading integrantes:', error);
    }
  };

  const openNewModal = () => {
    setModalMode('create');
    setSelectedGrupo(null);
    setFormData({
      nombre: '',
      carrera_id: carreras.length > 0 ? carreras[0].id : '',
      activo: true,
      sede_id: isGeneralAdmin ? '' : (sedeId || ''),
    });
    setShowModal(true);
  };

  const openEditModal = (grupo) => {
    setModalMode('edit');
    setSelectedGrupo(grupo);
    setFormData({
      nombre: grupo.nombre || '',
      carrera_id: grupo.carrera_id || '',
      activo: grupo.activo !== undefined ? grupo.activo : true,
      sede_id: grupo.sede_id || grupo.sede?.id || sedeId || '',
    });
    setShowModal(true);
  };

  const closeModal = () => {
    setShowModal(false);
    setSelectedGrupo(null);
  };

  const openIntegrantes = async (grupo) => {
    setSelectedGrupo(grupo);
    await loadIntegrantes(grupo.id);
    try {
      // TODO Sprint 3: paginar alumnos con server search — hoy carga 500 y filtra en cliente
      // Aumentado de 200 a 500 temporalmente para cubrir 200+ alumnos sin romper búsqueda cliente.
      // Límite backend actual caps per_page a 100 (Task 17), así que 500 se recorta a 100 hasta que se implemente search paginado.
      const data = await getAlumnos({ per_page: 500 });
      setAlumnos(data?.alumnos || []);
    } catch (error) {
      console.error('Error loading alumnos:', error);
    }
    setBusquedaAlumno('');
    setResultadosBusqueda([]);
    setShowIntegrantesModal(true);
  };

  const closeIntegrantesModal = () => {
    setShowIntegrantesModal(false);
    setSelectedGrupo(null);
    setIntegrantes([]);
    setShowDropdown(false);
  };

  // Escape cierra los modales inline (estos formularios no usan el componente Modal).
  useEffect(() => {
    if (!showModal && !showIntegrantesModal) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleEscape = (e) => {
      if (e.key !== 'Escape') return;
      if (showIntegrantesModal) closeIntegrantesModal();
      else if (showModal) closeModal();
    };
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = previousOverflow;
    };
  }, [showModal, showIntegrantesModal, closeModal, closeIntegrantesModal]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);

    try {
      // auto-assign sede for sede_admin, validate for general_admin
      let payload = { ...formData };
      if (!isGeneralAdmin) {
        payload.sede_id = sedeId;
      } else {
        if (!payload.sede_id) {
          toast.error('Seleccioná una sede');
          setSaving(false);
          return;
        }
        payload.sede_id = parseInt(payload.sede_id, 10);
      }
      // ensure carrera_id is int
      if (payload.carrera_id) payload.carrera_id = parseInt(payload.carrera_id, 10);

      if (modalMode === 'edit' && selectedGrupo) {
        // for edit, don't change sede_id via PUT (backend doesn't allow), but keep for validation
        const { sede_id: _omit, ...updateData } = payload;
        await updateGrupo(selectedGrupo.id, updateData);
      } else {
        await createGrupo(payload);
      }
      closeModal();
      loadGrupos();
    } catch (error) {
      toast.error(error.response?.data?.error || 'Error al guardar');
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await deleteGrupo(deleteTarget.id);
      toast.success('Grupo eliminado');
      setDeleteTarget(null);
      loadGrupos();
    } catch (error) {
      toast.error(error.response?.data?.error || 'Error al eliminar');
    } finally {
      setIsDeleting(false);
    }
  };

  // Buscador dinámico de alumnos - solo de la carrera del grupo
  const handleBusquedaChange = (e) => {
    const query = e.target.value;
    setBusquedaAlumno(query);
    
    if (query.length >= 2 && selectedGrupo) {
      // Filtrar alumnos que ya NO están en el grupo Y sean de la carrera del grupo
      const yaEnGrupo = integrantes.map(i => i.alumno_id);
      const carreraIdDelGrupo = selectedGrupo.carrera_id;
      
      const filtered = alumnos.filter(a => 
        !yaEnGrupo.includes(a.id) &&  // No esté ya en el grupo
        a.carrera_id === carreraIdDelGrupo &&  // Sea de la misma carrera
        (
          a.nombre?.toLowerCase().includes(query.toLowerCase()) ||
          a.apellido_paterno?.toLowerCase().includes(query.toLowerCase()) ||
          a.numero_control?.toLowerCase().includes(query.toLowerCase()) ||
          a.email?.toLowerCase().includes(query.toLowerCase())
        )
      ).slice(0, 10); // Máximo 10 resultados
      
      setResultadosBusqueda(filtered);
      setShowDropdown(true);
    } else {
      setShowDropdown(false);
    }
  };

  const seleccionarAlumno = async (alumno) => {
    setIntegranteSaving(true);
    try {
      await addIntegrante(selectedGrupo.id, parseInt(alumno.id));
      await loadIntegrantes(selectedGrupo.id);
      await loadGrupos(); // actualizar el contador de integrantes en la tabla
      setBusquedaAlumno('');
      setResultadosBusqueda([]);
      setShowDropdown(false);
    } catch (error) {
      toast.error(error.response?.data?.error || 'Error al agregar integrante');
    } finally {
      setIntegranteSaving(false);
    }
  };

  const handleConfirmRemoveIntegrante = async () => {
    if (!removeTarget || !selectedGrupo) return;
    setIsRemoving(true);
    try {
      await removeIntegrante(selectedGrupo.id, removeTarget.alumno_id);
      toast.success('Alumno removido del grupo');
      setRemoveTarget(null);
      await loadIntegrantes(selectedGrupo.id);
      await loadGrupos(); // actualizar el contador de integrantes en la tabla
    } catch (error) {
      toast.error(error.response?.data?.error || 'Error al remover');
    } finally {
      setIsRemoving(false);
    }
  };

  // Filtrar grupos
  const filteredGrupos = grupos.filter(g => {
    if (filtroCarrera && g.carrera_id !== parseInt(filtroCarrera)) return false;
    if (sedeFilter && isGeneralAdmin && g.sede_id !== undefined && g.sede_id !== null) {
      if (String(g.sede_id) !== String(sedeFilter)) return false;
    }
    if (searchTerm) {
      const search = searchTerm.toLowerCase();
      return g.nombre?.toLowerCase().includes(search);
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-800">Grupos</h1>
          <p className="text-gray-500 mt-1">
            Gestión de grupos y sus integrantes
          </p>
        </div>
        <Button onClick={openNewModal}>
          <Plus size={18} className="mr-2" />
          Nuevo Grupo
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <div className={`grid grid-cols-1 gap-4 ${isGeneralAdmin ? 'sm:grid-cols-3' : 'sm:grid-cols-2'}`}>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">
              Buscar grupo
            </label>
            <input
              type="text"
              placeholder="Buscar por nombre..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full px-4 py-2.5 rounded-xl input-glass"
            />
          </div>
          <Select label="Filtrar por carrera" value={filtroCarrera} onChange={(e) => setFiltroCarrera(e.target.value)}>
            <option value="">Todas las carreras</option>
            {carreras.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </Select>
          {isGeneralAdmin && (
            <Select label="Filtrar por sede" value={sedeFilter} onChange={(e) => setSedeFilter(e.target.value)}>
              <option value="">Todas las sedes</option>
              {sedes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.codigo} — {s.nombre}
                </option>
              ))}
            </Select>
          )}
        </div>
      </Card>

      {/* Table */}
      {loading ? (
        <Card>
          <TableSkeleton rows={8} columns={isGeneralAdmin ? 6 : 5} />
        </Card>
      ) : filteredGrupos.length === 0 ? (
        <Card>
          <EmptyState
            icon={Users}
            title="No hay grupos registrados"
            description="Crea el primer grupo para comenzar"
            actionLabel="Crear primer grupo"
            onAction={openNewModal}
          />
        </Card>
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left py-3 px-4 font-semibold text-gray-700">
                    Grupo
                  </th>
                  <th className="text-left py-3 px-4 font-semibold text-gray-700">
                    Carrera
                  </th>
                  {isGeneralAdmin && (
                    <th className="text-center py-3 px-4 font-semibold text-gray-700">
                      Sede
                    </th>
                  )}
                  <th className="text-center py-3 px-4 font-semibold text-gray-700">
                    Integrantes
                  </th>
                  <th className="text-center py-3 px-4 font-semibold text-gray-700">
                    Estado
                  </th>
                  <th className="text-center py-3 px-4 font-semibold text-gray-700">
                    Acciones
                  </th>
                </tr>
              </thead>
              <tbody>
                {filteredGrupos.map((grupo) => (
                  <tr
                    key={grupo.id}
                    className="border-b border-gray-100 hover:bg-gray-50"
                  >
                    <td className="py-3 px-4">
                      <span className="font-medium text-gray-800">
                        {grupo.nombre}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <span className="text-gray-600">
                        {grupo.carrera?.nombre || '-'}
                      </span>
                    </td>
                    {isGeneralAdmin && (
                      <td className="py-3 px-4 text-center">
                        {grupo.sede?.codigo ? (
                          <Badge variant={grupo.sede.codigo === 'TEO' ? 'primary' : grupo.sede.codigo === 'HUA' ? 'accent' : 'default'}>
                            {grupo.sede.codigo}
                          </Badge>
                        ) : grupo.sede_id ? (
                          <Badge variant={grupo.sede_id === 1 ? 'primary' : 'accent'}>{grupo.sede_id === 1 ? 'TEO' : grupo.sede_id === 2 ? 'HUA' : grupo.sede_id}</Badge>
                        ) : (
                          <span className="text-gray-400">-</span>
                        )}
                      </td>
                    )}
                    <td className="py-3 px-4 text-center">
                      <Badge variant="info">
                        {grupo.total_integrantes || 0}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-center">
                      <Badge variant={grupo.activo ? 'success' : 'danger'}>
                        {grupo.activo ? 'Activo' : 'Inactivo'}
                      </Badge>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center justify-center gap-2">
                        <button
                          onClick={() => openIntegrantes(grupo)}
                          className="p-2 hover:bg-blue-50 rounded-lg transition-colors"
                          title="Ver integrantes"
                        >
                          <Users size={18} className="text-blue-500" />
                        </button>
                        <button
                          onClick={() => openEditModal(grupo)}
                          className="p-2 hover:bg-primary-50 rounded-lg transition-colors"
                        >
                          <Edit size={18} className="text-primary-500" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(grupo)}
                          disabled={isDeleting && deleteTarget?.id === grupo.id}
                          className={`p-2 rounded-lg transition-colors ${isDeleting && deleteTarget?.id === grupo.id ? 'opacity-50 cursor-not-allowed' : 'hover:bg-red-50'}`}
                        >
                          {isDeleting && deleteTarget?.id === grupo.id ? (
                            <div className="w-4 h-4 border-2 border-red-500 border-t-transparent rounded-full animate-spin" />
                          ) : (
                            <Trash2 size={18} className="text-red-500" />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Modal Grupo */}
      {showModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card
            className="w-full max-w-lg"
            role="dialog"
            aria-modal="true"
            aria-label={modalMode === 'edit' ? 'Editar grupo' : 'Nuevo grupo'}
          >
            <div className="flex items-center justify-between p-6 border-b border-gray-200">
              <h2 className="text-xl font-bold text-gray-800">
                {modalMode === 'edit' ? 'Editar Grupo' : 'Nuevo Grupo'}
              </h2>
              <button
                onClick={closeModal}
                className="p-2 hover:bg-gray-100 rounded-lg"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">
                  Nombre del Grupo *
                </label>
                <input
                  type="text"
                  required
                  value={formData.nombre}
                  onChange={(e) => setFormData({ ...formData, nombre: e.target.value })}
                  className="w-full px-4 py-2.5 rounded-xl input-glass"
                  placeholder="Ej: A, B, 1-A"
                />
              </div>

              <Select
                label="Carrera"
                required
                value={formData.carrera_id}
                onChange={(e) => setFormData({ ...formData, carrera_id: parseInt(e.target.value) })}
              >
                <option value="">Seleccionar carrera</option>
                {carreras.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre}
                  </option>
                ))}
              </Select>

              {isGeneralAdmin ? (
                <Select
                  label="Sede"
                  required
                  value={formData.sede_id}
                  onChange={(e) => setFormData({ ...formData, sede_id: e.target.value })}
                >
                  <option value="">Seleccionar sede</option>
                  {sedes.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.codigo} — {s.nombre}
                    </option>
                  ))}
                  {sedes.length === 0 && (
                    <>
                      <option value="1">TEO — Teotitlán</option>
                      <option value="2">HUA — Huautla</option>
                    </>
                  )}
                </Select>
              ) : (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">Sede</label>
                  <div className="w-full px-4 py-2.5 rounded-xl bg-gray-50 border border-gray-200 text-sm text-gray-600">
                    {sedes.find((s) => String(s.id) === String(sedeId))?.codigo || (sedeId === 1 ? 'TEO' : sedeId === 2 ? 'HUA' : sedeId) || 'Auto-asignada'} — {sedes.find((s) => String(s.id) === String(sedeId))?.nombre || ''}
                    <span className="ml-2 text-xs text-gray-400">(auto-asignada)</span>
                  </div>
                </div>
              )}

              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="activo"
                  checked={formData.activo}
                  onChange={(e) => setFormData({ ...formData, activo: e.target.checked })}
                  className="w-4 h-4 rounded border-gray-300 text-primary-500"
                />
                <label htmlFor="activo" className="text-sm text-gray-700">
                  Grupo activo
                </label>
              </div>

              <div className="flex items-center justify-end gap-3 pt-4">
                <Button type="button" variant="ghost" onClick={closeModal}>
                  Cancelar
                </Button>
                <Button type="submit" disabled={saving}>
                  {saving ? 'Guardando...' : modalMode === 'edit' ? 'Actualizar' : 'Crear'}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      <ConfirmDialog
        isOpen={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        onConfirm={handleConfirmDelete}
        title="Eliminar grupo"
        message={deleteTarget ? `¿Eliminar el grupo "${deleteTarget.nombre}"?` : '¿Eliminar este grupo?'}
        impactSummary="Se eliminarán las asignaciones y se desasociarán sus integrantes. Esta acción no se puede deshacer."
        confirmText="Eliminar"
        variant="danger"
        isLoading={isDeleting}
      />

      <ConfirmDialog
        isOpen={!!removeTarget}
        onClose={() => setRemoveTarget(null)}
        onConfirm={handleConfirmRemoveIntegrante}
        title="Remover alumno"
        message={removeTarget ? `¿Remover a ${removeTarget.alumno?.nombre || ''} ${removeTarget.alumno?.apellido_paterno || ''} del grupo ${selectedGrupo?.nombre || ''}?` : '¿Remover este alumno del grupo?'}
        confirmText="Remover"
        variant="danger"
        isLoading={isRemoving}
      />

      {/* Modal Integrantes con buscador dinámico */}
      {showIntegrantesModal && selectedGrupo && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card
            role="dialog"
            aria-modal="true"
            aria-label={`Integrantes del grupo ${selectedGrupo.nombre}`}
            className="w-full max-w-2xl max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between p-6 border-b border-gray-200">
              <h2 className="text-xl font-bold text-gray-800">
                Integrantes - Grupo {selectedGrupo.nombre}
              </h2>
              <button onClick={closeIntegrantesModal} aria-label="Cerrar integrantes" className="p-2 hover:bg-gray-100 rounded-lg">
                ✕
              </button>
            </div>

            <div className="p-6 space-y-4">
              {/* Buscador dinámico */}
              <div className="relative">
                <label className="block text-sm font-medium text-gray-700 mb-1.5">
                  Buscar y agregar alumno
                </label>
                <div className="relative">
                  <input
                    type="text"
                    placeholder="Buscar por nombre, número de control o email..."
                    value={busquedaAlumno}
                    onChange={handleBusquedaChange}
                    onFocus={() => busquedaAlumno.length >= 2 && setShowDropdown(true)}
                    className="w-full px-4 py-2.5 pl-10 rounded-xl input-glass"
                  />
                  <Search size={18} className="absolute left-3 top-3 text-gray-400" />
                </div>
                
                {/* Dropdown de resultados */}
                {showDropdown && resultadosBusqueda.length > 0 && (
                  <div className="absolute z-10 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-y-auto">
                    {resultadosBusqueda.map((alumno) => (
                      <button
                        key={alumno.id}
                        onClick={() => seleccionarAlumno(alumno)}
                        disabled={integranteSaving}
                        className="w-full px-4 py-3 text-left hover:bg-gray-50 flex items-center justify-between border-b border-gray-100 last:border-b-0"
                      >
                        <div>
                          <p className="font-medium text-gray-800">
                            {alumno.nombre} {alumno.apellido_paterno} {alumno.apellido_materno}
                          </p>
                          <p className="text-sm text-gray-500">
                            {alumno.numero_control} • {alumno.email}
                          </p>
                        </div>
                        <UserPlus size={18} className="text-green-500" />
                      </button>
                    ))}
                  </div>
                )}
                {showDropdown && busquedaAlumno.length >= 2 && resultadosBusqueda.length === 0 && (
                  <div className="absolute z-10 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg p-4 text-center text-gray-500">
                    No se encontraron alumnos
                  </div>
                )}
              </div>

              {/* Lista de integrantes */}
              <div className="space-y-2">
                {integrantes.length === 0 ? (
                  <p className="text-center text-gray-500 py-8">
                    No hay integrantes en este grupo
                  </p>
                ) : (
                  <>
                    <h3 className="font-medium text-gray-700">
                      Lista de integrantes ({integrantes.length})
                    </h3>
                    {integrantes.map((i) => (
                      <div
                        key={i.id}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                      >
                        <div>
                          <p className="font-medium text-gray-800">
                            {i.alumno?.nombre} {i.alumno?.apellido_paterno}
                          </p>
                          <p className="text-sm text-gray-500">
                            {i.alumno?.numero_control}
                          </p>
                        </div>
                        <button
                          onClick={() => setRemoveTarget(i)}
                          className="p-2 hover:bg-red-50 rounded-lg"
                          title="Remover del grupo"
                        >
                          <UserMinus size={18} className="text-red-500" />
                        </button>
                      </div>
                    ))}
                  </>
                )}
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}