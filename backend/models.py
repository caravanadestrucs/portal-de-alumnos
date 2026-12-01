"""
Modelos de datos para el Portal de Calificaciones
Universidad Felipe Villanueva
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# ============================================================
# MODELO DE CONFIGURACION (Key-Value)
# ============================================================
class Config(db.Model):
    """Modelo key-value para configuración del sistema (SMTP, personalización, etc.)"""
    __tablename__ = 'config'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'key': self.key,
            'value': self.value,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


# ============================================================
# MODELO DE SEDE
# ============================================================
class Sede(db.Model):
    """Sede / campus (TEO/HUA) for multitenancy."""
    __tablename__ = 'sedes'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    codigo = db.Column(db.String(10), unique=True, nullable=False)
    direccion = db.Column(db.String(255), nullable=True)
    activa = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'codigo': self.codigo,
            'direccion': self.direccion,
            'activa': self.activa,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# MODELO DE ADMIN
# ============================================================
class Admin(db.Model):
    """Modelo de Administrador"""
    __tablename__ = 'admins'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    nombre = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    role = db.Column(db.Enum('general_admin', 'sede_admin', name='admin_role_enum'), nullable=False, default='general_admin')
    sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id'), nullable=True, index=True)

    sede = db.relationship('Sede', backref='admins')

    __table_args__ = (
        db.CheckConstraint(
            "(role='general_admin' AND sede_id IS NULL) OR (role='sede_admin' AND sede_id IS NOT NULL)",
            name='ck_admin_role_sede'
        ),
    )
    
    # Relaciones
    notas_remision = db.relationship('NotaRemision', backref='creado_por', lazy='dynamic')
    
    def set_password(self, password):
        """Establece la contraseña hasheada con bcrypt"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verifica la contraseña"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'nombre': self.nombre,
            'role': self.role,
            'sede_id': self.sede_id,
            'sede': self.sede.to_dict() if self.sede else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Carrera(db.Model):
    """Modelo de Carrera"""
    __tablename__ = 'carreras'
    
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    codigo = db.Column(db.String(20), unique=True, nullable=False)
    descripcion = db.Column(db.Text)
    activa = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relaciones con cascade
    materias = db.relationship('Materia', backref='carrera', 
                            lazy='dynamic', cascade='all, delete-orphan')
    alumnos = db.relationship('Alumno', backref='carrera', 
                            lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self, include_materias=False):
        data = {
            'id': self.id,
            'nombre': self.nombre,
            'codigo': self.codigo,
            'descripcion': self.descripcion,
            'activa': self.activa,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        if include_materias:
            data['materias'] = [m.to_dict() for m in self.materias.all()]
        return data


class Materia(db.Model):
    """Modelo de Materia"""
    __tablename__ = 'materias'
    
    id = db.Column(db.Integer, primary_key=True)
    carrera_id = db.Column(db.Integer, db.ForeignKey('carreras.id', ondelete='CASCADE'), nullable=False, index=True)
    nombre = db.Column(db.String(150), nullable=False)
    codigo = db.Column(db.String(20), nullable=False)
    creditos = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Non-destructive integrity: same code reusable per carrera, unique within it.
    # (Enforced at the DB level on fresh creates/migrations; pre-existing
    # duplicates must be deduped first — see backend/MYSQL_PLAN.md step M2.)
    __table_args__ = (
        db.UniqueConstraint('carrera_id', 'codigo', name='uq_materia_carrera_codigo'),
    )
    
    # Relaciones
    calificaciones = db.relationship('Calificacion', backref='materia', 
                            lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def cuatrimestre(self):
        """Cuatrimestre derivado del código ISC<cuatri><seq> (ej. ISC0302 → 3)."""
        import re
        m = re.match(r'^[A-Za-z]+(\d{2})(\d{2})$', self.codigo or '')
        return int(m.group(1)) if m else None

    def to_dict(self):
        return {
            'id': self.id,
            'carrera_id': self.carrera_id,
            'nombre': self.nombre,
            'codigo': self.codigo,
            'creditos': self.creditos,
            'cuatrimestre': self.cuatrimestre,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Alumno(db.Model):
    """Modelo de Alumno"""
    __tablename__ = 'alumnos'
    
    id = db.Column(db.Integer, primary_key=True)
    numero_control = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido_paterno = db.Column(db.String(100), nullable=False)
    apellido_materno = db.Column(db.String(100))
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    carrera_id = db.Column(db.Integer, db.ForeignKey('carreras.id'), nullable=False)
    sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id'), nullable=False, index=True)
    activo = db.Column(db.Boolean, default=True)
    fecha_registro = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Temp credentials (bulk email 24h expiry)
    temp_password_hash = db.Column(db.String(256), nullable=True)
    temp_password_expires_at = db.Column(db.DateTime, nullable=True)
    must_change_password = db.Column(db.Boolean, default=False)

    # Requisitos de Titulación
    servicio_social = db.Column(db.Boolean, default=False)
    examen_idiomas = db.Column(db.Boolean, default=False)
    credenciales_completas = db.Column(db.Boolean, default=False)
    documentacion_completa = db.Column(db.Boolean, default=False)

    sede = db.relationship('Sede', backref='alumnos')
    
    # Relaciones con cascade para eliminación completa
    calificaciones = db.relationship('Calificacion', backref='alumno', 
                            lazy='dynamic', cascade='all, delete-orphan')
    practicas = db.relationship('PracticaProfesional', backref='alumno', 
                            lazy='dynamic', cascade='all, delete-orphan')
    notas_remision = db.relationship('NotaRemision', backref='alumno', 
                            lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Establece la contraseña hasheada con bcrypt"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verifica la contraseña"""
        return check_password_hash(self.password_hash, password)
    
    @property
    def nombre_completo(self):
        """Retorna el nombre completo del alumno"""
        parts = [self.nombre, self.apellido_paterno]
        if self.apellido_materno:
            parts.append(self.apellido_materno)
        return ' '.join(parts)
    
    def to_dict(self, include_carrera=True):
        data = {
            'id': self.id,
            'numero_control': self.numero_control,
            'nombre': self.nombre,
            'apellido_paterno': self.apellido_paterno,
            'apellido_materno': self.apellido_materno,
            'nombre_completo': self.nombre_completo,
            'email': self.email,
            'carrera_id': self.carrera_id,
            'sede_id': self.sede_id,
            'sede': self.sede.to_dict() if self.sede else None,
            'activo': self.activo,
            'fecha_registro': self.fecha_registro.isoformat() if self.fecha_registro else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'servicio_social': self.servicio_social,
            'examen_idiomas': self.examen_idiomas,
            'credenciales_completas': self.credenciales_completas,
            'documentacion_completa': self.documentacion_completa,
        }
        if include_carrera and self.carrera:
            data['carrera'] = self.carrera.to_dict()
        return data
    
    def to_dict_public(self):
        """Versión pública para el portal del alumno"""
        return {
            'id': self.id,
            'numero_control': self.numero_control,
            'nombre': self.nombre,
            'apellido_paterno': self.apellido_paterno,
            'apellido_materno': self.apellido_materno,
            'nombre_completo': self.nombre_completo,
            'email': self.email,
            'carrera': self.carrera.nombre if self.carrera else None,
            'sede_id': self.sede_id,
            'servicio_social': self.servicio_social,
            'examen_idiomas': self.examen_idiomas,
            'credenciales_completas': self.credenciales_completas,
            'documentacion_completa': self.documentacion_completa,
        }


class Calificacion(db.Model):
    """Modelo de Calificación"""
    __tablename__ = 'calificaciones'
    
    id = db.Column(db.Integer, primary_key=True)
    alumno_id = db.Column(db.Integer, db.ForeignKey('alumnos.id', ondelete='CASCADE'), nullable=False, index=True)
    materia_id = db.Column(db.Integer, db.ForeignKey('materias.id', ondelete='CASCADE'), nullable=False, index=True)
    
    # Asistencia (5 periodos)
    asistencia_1 = db.Column(db.Integer, default=0)  # 0-1
    asistencia_2 = db.Column(db.Integer, default=0)
    asistencia_3 = db.Column(db.Integer, default=0)
    asistencia_4 = db.Column(db.Integer, default=0)
    asistencia_5 = db.Column(db.Integer, default=0)
    
    # Prácticas (0-10)
    practica_1 = db.Column(db.Float, default=0)
    practica_2 = db.Column(db.Float, default=0)

    # Extra (recuperación, ordinario, etc.)
    extra_1 = db.Column(db.Float, default=0)
    extra_2 = db.Column(db.Float, default=0)

    # Calificación final (0-10)
    calificacion_final = db.Column(db.Float, default=0)
    
    periodo = db.Column(db.String(20))  # ej: "Enero-Abril 2026"
    anio = db.Column(db.Integer)
    periodo_id = db.Column(db.Integer, db.ForeignKey('periodos.id'), nullable=True, index=True)

    # NOTE: named periodo_obj (not periodo) — `periodo` is the legacy string
    # column and must stay untouched; a relationship named `periodo` would
    # silently unmap that column (verified empirically 2026-09-08).
    periodo_obj = db.relationship('Periodo')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relaciones únicas para evitar duplicados
    # TODO(C2/H2/M2 - backfill pending, see backend/MYSQL_PLAN.md):
    # periodo/anio legacy NULLs are NOT touched here. The composite unique
    # below treats NULL as distinct (same in SQLite and MySQL/InnoDB), so
    # rows with NULL periodo/anio can still duplicate logically. Do NOT add
    # NOT NULL yet: backfill periodo_id/anio from the legacy string column
    # first (plan steps C2/H2), then enforce. No data migration in this change.
    __table_args__ = (
        db.UniqueConstraint('alumno_id', 'materia_id', 'periodo', 'anio', name='uq_calificacion_unique'),
        db.Index('ix_calificacion_alumno_materia', 'alumno_id', 'materia_id'),
    )
    
    @property
    def promedio_asistencia(self):
        """Calcula el promedio de asistencia"""
        vals = [self.asistencia_1, self.asistencia_2, self.asistencia_3, self.asistencia_4, self.asistencia_5]
        total = sum(v or 0 for v in vals)
        return round(total / 5 * 100, 1) if total > 0 else 0
    
    @property
    def promedio_practicas(self):
        """Calcula el promedio de prácticas (None-safe)."""
        p1 = self.practica_1 or 0
        p2 = self.practica_2 or 0
        if p1 > 0 and p2 > 0:
            return round((p1 + p2) / 2, 1)
        elif p1 > 0:
            return p1
        elif p2 > 0:
            return p2
        return 0

    @property
    def calificacion_efectiva(self):
        """Calificación efectiva: final si >0, si no promedio de prácticas.

        Regla de negocio: una calificación final de 0/NULL se considera
        "sin calificar" y se sustituye por el desempeño de prácticas cuando
        existe, para no inflar reprobados en reportes/historial.
        """
        final = self.calificacion_final or 0
        if final > 0:
            return final
        pp = self.promedio_practicas or 0
        return pp if pp > 0 else None
    
    def to_dict(self):
        return {
            'id': self.id,
            'alumno_id': self.alumno_id,
            'materia_id': self.materia_id,
            'materia': self.materia.to_dict() if self.materia else None,
            'asistencia_1': self.asistencia_1,
            'asistencia_2': self.asistencia_2,
            'asistencia_3': self.asistencia_3,
            'asistencia_4': self.asistencia_4,
            'asistencia_5': self.asistencia_5,
            'asistencia': {
                '1': self.asistencia_1,
                '2': self.asistencia_2,
                '3': self.asistencia_3,
                '4': self.asistencia_4,
                '5': self.asistencia_5
            },
            'promedio_asistencia': self.promedio_asistencia,
            'practica_1': self.practica_1,
            'practica_2': self.practica_2,
            'extra_1': self.extra_1,
            'extra_2': self.extra_2,
            'promedio_practicas': self.promedio_practicas,
            'calificacion_final': self.calificacion_final,
            'calificacion_efectiva': self.calificacion_efectiva,
            'periodo': self.periodo,
            'anio': self.anio,
            'periodo_id': self.periodo_id,
            'periodo_nombre': self.periodo_obj.nombre if self.periodo_obj else 'Sin periodo',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class PracticaProfesional(db.Model):
    """Modelo de Práctica Profesional"""
    __tablename__ = 'practicas_profesionales'
    
    id = db.Column(db.Integer, primary_key=True)
    alumno_id = db.Column(db.Integer, db.ForeignKey('alumnos.id'), nullable=False)
    numero_practica = db.Column(db.Integer, nullable=False)  # 1 o 2
    
    nombre_empresa = db.Column(db.String(200))
    horas = db.Column(db.Integer, default=480)
    fecha_inicio = db.Column(db.Date)
    fecha_fin = db.Column(db.Date)
    estado = db.Column(db.String(20), default='pendiente')  # pendiente, en_curso, completada
    
    reporte_entregado = db.Column(db.Boolean, default=False)
    validada = db.Column(db.Boolean, default=False)
    observaciones = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('alumno_id', 'numero_practica', name='uq_practica_unique'),
    )
    
    @property
    def esta_completada(self):
        """Verifica si la práctica está completada y validada"""
        return self.reporte_entregado and self.validada
    
    def to_dict(self):
        return {
            'id': self.id,
            'alumno_id': self.alumno_id,
            'numero_practica': self.numero_practica,
            'nombre_empresa': self.nombre_empresa,
            'horas': self.horas,
            'estado': self.estado,
            'fecha_inicio': self.fecha_inicio.isoformat() if self.fecha_inicio else None,
            'fecha_fin': self.fecha_fin.isoformat() if self.fecha_fin else None,
            'reporte_entregado': self.reporte_entregado,
            'validada': self.validada,
            'esta_completada': self.esta_completada,
            'observaciones': self.observaciones,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class NotaRemision(db.Model):
    """Modelo de Nota de Remisión (Pagos)"""
    __tablename__ = 'notas_remision'
    
    id = db.Column(db.Integer, primary_key=True)
    alumno_id = db.Column(db.Integer, db.ForeignKey('alumnos.id'), nullable=False)
    
    concepto = db.Column(db.String(255), nullable=False)
    monto = db.Column(db.Float, nullable=False)
    
    fecha_emision = db.Column(db.Date, default=datetime.utcnow)
    fecha_corte = db.Column(db.Date)  # Fecha límite para pagar sin mora
    pagada = db.Column(db.Boolean, default=False)
    fecha_pago = db.Column(db.Date)
    
    created_by_id = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @property
    def intereses_mora(self):
        """Calcula los intereses por mora (5 pesos por día después de fecha_corte)"""
        if self.pagada or not self.fecha_corte or not self.fecha_pago:
            return 0
        
        if self.fecha_pago <= self.fecha_corte:
            return 0
        
        dias_retraso = (self.fecha_pago - self.fecha_corte).days
        if dias_retraso > 0:
            return dias_retraso * 5
        return 0
    
    @property
    def monto_total(self):
        """Monto total incluyendo intereses por mora"""
        return self.monto + self.intereses_mora
    
    def to_dict(self):
        return {
            'id': self.id,
            'alumno_id': self.alumno_id,
            'alumno': self.alumno.to_dict_public() if self.alumno else None,
            'concepto': self.concepto,
            'monto': self.monto,
            'fecha_emision': self.fecha_emision.isoformat() if self.fecha_emision else None,
            'fecha_corte': self.fecha_corte.isoformat() if self.fecha_corte else None,
            'pagada': self.pagada,
            'fecha_pago': self.fecha_pago.isoformat() if self.fecha_pago else None,
            'intereses_mora': self.intereses_mora,
            'monto_total': self.monto_total,
            'created_by': self.creado_por.nombre if self.creado_por else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# MODELO DE PROFESOR
# ============================================================
class Profesor(db.Model):
    """Modelo de Profesor"""
    __tablename__ = 'profesores'
    
    id = db.Column(db.Integer, primary_key=True)
    numero_empleado = db.Column(db.String(20), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellido_paterno = db.Column(db.String(100), nullable=False)
    apellido_materno = db.Column(db.String(100))
    titulo = db.Column(db.String(50))  # Dr., Mtro., Lic., Ing., etc.
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    activo = db.Column(db.Boolean, default=True)
    sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id', name='fk_profesor_sede'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    sede = db.relationship('Sede', backref='profesores')
    
    # Relaciones con cascade
    asignaciones = db.relationship('Asignacion', backref='profesor', 
                            lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Establece la contraseña hasheada"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verifica la contraseña"""
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'numero_empleado': self.numero_empleado,
            'nombre': self.nombre,
            'apellido_paterno': self.apellido_paterno,
            'apellido_materno': self.apellido_materno,
            'nombre_completo': f"{self.titulo or ''} {self.nombre} {self.apellido_paterno}".strip(),
            'titulo': self.titulo,
            'email': self.email,
            'activo': self.activo,
            'sede_id': self.sede_id,
            'sede': self.sede.to_dict() if self.sede else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# MODELO DE GRUPO
# ============================================================
class Grupo(db.Model):
    """Modelo de Grupo"""
    __tablename__ = 'grupos'
    
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False)  #ej: "A", "B"
    carrera_id = db.Column(db.Integer, db.ForeignKey('carreras.id'), nullable=False, index=True)
    sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id'), nullable=False, index=True)
    periodo = db.Column(db.String(20), nullable=True)
    anio = db.Column(db.Integer, nullable=True)
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Non-destructive integrity: same group name reusable across different
    # carrera/sede/periodo, unique within that tuple. periodo/anio are
    # nullable legacy columns; NULLs compare as distinct (SQLite + MySQL),
    # so this stays permissive until the backfill (see MYSQL_PLAN.md).
    __table_args__ = (
        db.UniqueConstraint('nombre', 'carrera_id', 'sede_id', 'periodo', 'anio',
                            name='uq_grupo_nombre_carrera_sede_periodo'),
    )
    
    # Relaciones
    carrera = db.relationship('Carrera', backref='grupos')
    sede = db.relationship('Sede', backref='grupos')
    asignaciones = db.relationship('Asignacion', backref='grupo', lazy='dynamic')
    integrantes = db.relationship('GrupoIntegrante', backref='grupo', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'carrera_id': self.carrera_id,
            'carrera': self.carrera.to_dict() if self.carrera else None,
            'sede_id': self.sede_id,
            'sede': self.sede.to_dict() if self.sede else None,
            'periodo': self.periodo,
            'anio': self.anio,
            'activo': self.activo,
            'total_integrantes': self.integrantes.count(),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# MODELO DE INTEGRANTE DE GRUPO
# ============================================================
class GrupoIntegrante(db.Model):
    """Alumnos que pertenecen a un grupo"""
    __tablename__ = 'grupo_integrantes'
    
    id = db.Column(db.Integer, primary_key=True)
    grupo_id = db.Column(db.Integer, db.ForeignKey('grupos.id', ondelete='CASCADE'), nullable=False, index=True)
    alumno_id = db.Column(db.Integer, db.ForeignKey('alumnos.id', ondelete='CASCADE'), nullable=False, index=True)
    fecha_agregado = db.Column(db.DateTime, default=datetime.utcnow)

    # Non-destructive integrity: one row per (grupo, alumno). Dedup existing
    # duplicates before creating this constraint on a live DB (MYSQL_PLAN.md).
    __table_args__ = (
        db.UniqueConstraint('grupo_id', 'alumno_id', name='uq_grupo_integrante_unique'),
    )
    
    # Relaciones
    alumno = db.relationship('Alumno', backref='grupos_asociados')
    
    def to_dict(self):
        return {
            'id': self.id,
            'grupo_id': self.grupo_id,
            'alumno_id': self.alumno_id,
            'alumno': self.alumno.to_dict_public() if self.alumno else None,
            'fecha_agregado': self.fecha_agregado.isoformat() if self.fecha_agregado else None
        }


class Periodo(db.Model):
    """Catálogo de períodos (Enero-Abril 2026, Regular, ...)."""
    __tablename__ = 'periodos'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), unique=True, nullable=False)
    fecha_inicio = db.Column(db.Date, nullable=True)
    fecha_fin = db.Column(db.Date, nullable=True)
    activa = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'fecha_inicio': self.fecha_inicio.isoformat() if self.fecha_inicio else None,
            'fecha_fin': self.fecha_fin.isoformat() if self.fecha_fin else None,
            'activa': self.activa,
        }


# ============================================================
# MODELO DE ASIGNACION
# ============================================================
class Asignacion(db.Model):
    """Asignación de profesor a materia para un grupo"""
    __tablename__ = 'asignaciones'
    
    id = db.Column(db.Integer, primary_key=True)
    profesor_id = db.Column(db.Integer, db.ForeignKey('profesores.id', ondelete='CASCADE'), nullable=False)
    materia_id = db.Column(db.Integer, db.ForeignKey('materias.id', ondelete='CASCADE'), nullable=False)
    grupo_id = db.Column(db.Integer, db.ForeignKey('grupos.id', ondelete='CASCADE'), nullable=False)
    periodo_id = db.Column(db.Integer, db.ForeignKey('periodos.id'), nullable=True, index=True)
    
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=False)
    
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relaciones
    materia = db.relationship('Materia', backref='asignaciones')
    periodo = db.relationship('Periodo', backref='asignaciones')
    
    def puede_editar_calificaciones(self):
        """Verifica si actualmente está dentro del período de gestión de calificaciones"""
        from datetime import date
        today = date.today()
        return self.activo and self.fecha_inicio <= today <= self.fecha_fin
    
    def to_dict(self):
        return {
            'id': self.id,
            'profesor_id': self.profesor_id,
            'profesor': self.profesor.to_dict() if self.profesor else None,
            'materia_id': self.materia_id,
            'materia': self.materia.to_dict() if self.materia else None,
            'grupo_id': self.grupo_id,
            'grupo': self.grupo.to_dict() if self.grupo else None,
            'periodo_id': self.periodo_id,
            'periodo_nombre': self.periodo.nombre if self.periodo else 'Sin periodo',
            'fecha_inicio': self.fecha_inicio.isoformat() if self.fecha_inicio else None,
            'fecha_fin': self.fecha_fin.isoformat() if self.fecha_fin else None,
            'puede_editar': self.puede_editar_calificaciones(),
            'activo': self.activo,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# MODELO WIKI — Sede-scoped manuals
#
# NULL-UNIQUE CAVEAT (do NOT "fix" with a data migration here):
# WikiPage has UNIQUE(sede_id, slug) where sede_id NULL means "global".
# Both SQLite and MySQL/InnoDB treat NULL as distinct inside a UNIQUE
# constraint, so the DB happily stores several ('global', NULL, 'guia')
# rows with the same slug — the constraint does NOT enforce global-slug
# uniqueness. Same holds for any composite UNIQUE with a nullable member
# (e.g. Grupo.periodo/anio, Calificacion.periodo/anio).
# Enforcement for the NULL case therefore lives at the app level:
# routes check `sede_id IS NULL` explicitly before insert (see
# is_wiki_slug_taken() below and routes/wiki.py create_page), and the
# 409 response is the real uniqueness guarantee for global pages.
# A future backfill could replace NULL with a sentinel (e.g. sede_id=0),
# but that changes scoping semantics everywhere — explicitly out of scope.
# ============================================================
def is_wiki_slug_taken(sede_id, slug, exclude_id=None):
    """App-level uniqueness check for (sede_id, slug), NULL-safe.

    The DB UNIQUE(sede_id, slug) ignores NULL==NULL, so this helper is the
    temporary enforcement for global pages (sede_id IS NULL). Returns True
    when another page already owns the pair. `exclude_id` skips one row
    (useful for updates that must not collide with themselves).
    """
    query = WikiPage.query.filter(WikiPage.slug == slug)
    if sede_id is None:
        query = query.filter(WikiPage.sede_id.is_(None))
    else:
        query = query.filter(WikiPage.sede_id == sede_id)
    if exclude_id is not None:
        query = query.filter(WikiPage.id != exclude_id)
    return query.first() is not None


class WikiPage(db.Model):
    """Sede-scoped wiki page. sede_id NULL = global visible to all tenants."""
    __tablename__ = 'wiki_pages'

    id = db.Column(db.Integer, primary_key=True)
    sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id'), nullable=True, index=True)
    slug = db.Column(db.String(120), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    body_markdown = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    sede = db.relationship('Sede', backref='wiki_pages')
    author = db.relationship('Admin', backref='wiki_pages', foreign_keys=[created_by])

    __table_args__ = (
        db.UniqueConstraint('sede_id', 'slug', name='uq_wiki_slug_sede'),
        db.Index('ix_wiki_pages_sede_slug', 'sede_id', 'slug'),
    )

    def to_dict(self, include_body=True):
        data = {
            'id': self.id,
            'sede_id': self.sede_id,
            'sede': self.sede.to_dict() if self.sede else None,
            'slug': self.slug,
            'title': self.title,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_body:
            data['body_markdown'] = self.body_markdown
            data['body'] = self.body_markdown
        return data


class WikiRevision(db.Model):
    """Immutable revision of a WikiPage."""
    __tablename__ = 'wiki_revisions'

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey('wiki_pages.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=True)
    body_markdown = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    page = db.relationship('WikiPage', backref=db.backref('revisions', cascade='all, delete-orphan', lazy='dynamic'))
    author = db.relationship('Admin', backref='wiki_revisions', foreign_keys=[created_by])

    def to_dict(self):
        return {
            'id': self.id,
            'page_id': self.page_id,
            'title': self.title,
            'body_markdown': self.body_markdown,
            'body': self.body_markdown,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class WikiAttachment(db.Model):
    """File attached to a wiki page stored on disk."""
    __tablename__ = 'wiki_attachments'

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey('wiki_pages.id', ondelete='CASCADE'), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    path = db.Column(db.String(500), nullable=False)
    mime = db.Column(db.String(120), nullable=True)
    size = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.Integer, db.ForeignKey('admins.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    page = db.relationship('WikiPage', backref=db.backref('attachments', cascade='all, delete-orphan', lazy='dynamic'))
    author = db.relationship('Admin', backref='wiki_attachments', foreign_keys=[created_by])

    def to_dict(self):
        return {
            'id': self.id,
            'page_id': self.page_id,
            'filename': self.filename,
            'path': self.path,
            'mime': self.mime,
            'size': self.size,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# ============================================================
# MODELO DE AUDITORIA — ?sede_id explícito de general (Slice 1 Task 5)
# ============================================================
class AuditLog(db.Model):
    """Best-effort audit of general acting with an explicit sede target."""
    __tablename__ = 'audit_log'

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, nullable=False, index=True)
    actor_role = db.Column(db.String(30), nullable=False)
    method = db.Column(db.String(10), nullable=False)
    path = db.Column(db.String(300), nullable=False)
    target_sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id', name='fk_audit_sede'), nullable=True, index=True)
    resource_ids = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


# ============================================================
# HISTORIAL DE TRASLADOS — append-only (Slice 1 Task 7)
# ============================================================
class SedeTransferHistory(db.Model):
    __tablename__ = 'sede_transfer_history'
    id = db.Column(db.Integer, primary_key=True)
    alumno_id = db.Column(db.Integer, db.ForeignKey('alumnos.id', name='fk_hist_alumno'), nullable=False, index=True)
    origin_sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id', name='fk_hist_origin'), nullable=False)
    dest_sede_id = db.Column(db.Integer, db.ForeignKey('sedes.id', name='fk_hist_dest'), nullable=False)
    actor_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


# ============================================================
# AUDITORÍA DE CALIFICACIONES — append-only
# ============================================================
class CalificacionAudit(db.Model):
    __tablename__ = 'calificacion_audit'
    id = db.Column(db.Integer, primary_key=True)
    calificacion_id = db.Column(db.Integer, nullable=True, index=True)
    alumno_id = db.Column(db.Integer, nullable=False, index=True)
    materia_id = db.Column(db.Integer, nullable=False, index=True)
    accion = db.Column(db.String(20), nullable=False)  # create | update | delete
    actor_id = db.Column(db.Integer, nullable=True)
    actor_role = db.Column(db.String(30), nullable=True)
    snapshot = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

