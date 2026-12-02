import { X } from 'lucide-react';
import { useEffect, useRef } from 'react';

export default function Modal({ isOpen, onClose, title, children, size = 'md', footer }) {
  const modalRef = useRef(null);

  // `onClose` suele ser una flecha inline del padre: si entra en las dependencias,
  // cada tecla re-ejecuta el efecto y roba el foco al botón de cerrar.
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!isOpen) return;
    const overflowAnterior = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleEsc = (e) => { if (e.key === 'Escape') onCloseRef.current(); };
    document.addEventListener('keydown', handleEsc);

    // Enfocar el primer campo del formulario una sola vez al abrir, no el botón ✕.
    const selector = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    const firstField = modalRef.current?.querySelector('input:not([disabled]), select:not([disabled]), textarea:not([disabled])');
    (firstField || modalRef.current?.querySelector(selector))?.focus();

    const handleTab = (e) => {
      if (e.key !== 'Tab') return;
      const focusable = modalRef.current?.querySelectorAll(selector);
      if (!focusable?.length) return;
      const first = focusable[0], last = focusable[focusable.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', handleTab);

    // Si el usuario llenó parte del formulario, avisar antes de abandonar la página.
    const warnUnload = (e) => {
      const fields = modalRef.current?.querySelectorAll('input, textarea, select');
      const hasValue = fields && Array.from(fields).some(
        (el) => el.type !== 'checkbox' && String(el.value || '').trim() !== ''
      );
      if (!hasValue) return;
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', warnUnload);

    return () => {
      document.body.style.overflow = overflowAnterior;
      document.removeEventListener('keydown', handleEsc);
      document.removeEventListener('keydown', handleTab);
      window.removeEventListener('beforeunload', warnUnload);
    };
  }, [isOpen]);

  if (!isOpen) return null;

  // Clic accidental fuera del modal: no perder lo que el usuario ya escribió.
  const cerrarPorBackdrop = () => {
    const campos = modalRef.current?.querySelectorAll('input, textarea, select');
    const sucio = campos && Array.from(campos).some(
      (el) => el.type !== 'checkbox' && String(el.value || '').trim() !== ''
    );
    if (sucio && !window.confirm('¿Descartar los cambios?')) return;
    onCloseRef.current();
  };

  const sizes = { sm: 'max-w-md', md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-4xl', full: 'max-w-6xl' };
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={cerrarPorBackdrop} aria-hidden="true" />
      <div ref={modalRef} role="dialog" aria-modal="true" aria-labelledby="modal-title" className={`relative w-full ${sizes[size]} glass rounded-2xl shadow-2xl animate-fadeIn max-h-[90vh] flex flex-col`}>
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <h2 id="modal-title" className="text-xl font-bold text-gray-800">{title}</h2>
          <button onClick={onClose} aria-label="Cerrar modal" className="p-2 rounded-lg hover:bg-gray-100 transition-colors">
            <X size={20} className="text-gray-500" />
          </button>
        </div>
        {/* min-h-0 permite que el área se contraiga y el footer siga visible en ventanas bajas */}
        <div className="flex-1 min-h-0 overflow-y-auto p-6">{children}</div>
        {footer && <div className="flex shrink-0 items-center justify-end gap-3 p-6 border-t border-gray-200">{footer}</div>}
      </div>
    </div>
  );
}
