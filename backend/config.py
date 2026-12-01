"""
Portal FV configuration.
Development defaults to MySQL; SQLite only when USE_SQLITE=true.
Production requires secrets via env (no hardcoded fallbacks).
"""
import logging
import os
import pathlib
from datetime import timedelta

try:
    from dotenv import load_dotenv
    # Load backend/.env if present (local dev)
    _env_path = pathlib.Path(__file__).resolve().parent / ".env"
    if _env_path.exists():
        load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

logger = logging.getLogger(__name__)

# Dev-only placeholder secrets (>=32 chars to silence InsecureKeyLengthWarning).
# NEVER use these values in production; ProductionConfig refuses to boot with them unset.
_DEV_JWT_FALLBACK = '43a26e541b4601e9ddbeeef4b654ac465b51d3b471ecd12a83e6c1c458b300e4'
_DEV_SECRET_FALLBACK = '43a26e541b4601e9ddbeeef4b654ac465b51d3b471ecd12a83e6c1c458b300e4'
# Dev-only MySQL placeholder password (never a real secret).
_DEV_MYSQL_PASSWORD_FALLBACK = 'dev_only_change_me'


def _build_mysql_uri(host, port, user, password, database):
    """Build a mysql+pymysql SQLAlchemy URI from parts (no secret defaults)."""
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}"


def _mysql_parts(prefix="MYSQL_"):
    """Read MySQL connection parts from env with non-secret dev defaults."""
    return {
        'host': os.environ.get(prefix + 'HOST', 'localhost'),
        'port': os.environ.get(prefix + 'PORT', '3306'),
        'user': os.environ.get(prefix + 'USER', 'portal_user'),
        'password': os.environ.get(prefix + 'PASSWORD', ''),
        'database': os.environ.get(prefix + 'DATABASE', 'portal'),
    }


class Config:
    """Base configuration"""
    # Allow disabling throttling in local audits / load tests.
    RATELIMIT_ENABLED = os.environ.get('RATELIMIT_ENABLED', 'true').lower() == 'true'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)

    # SQLAlchemy
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
    }

    # Mail / Bulk
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', '587') or 587)
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '') or os.environ.get('MAIL_USER', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() == 'true'
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', '') or os.environ.get('MAIL_USERNAME', '')
    BULK_EMAIL_ENABLED = os.environ.get('BULK_EMAIL_ENABLED', 'true').lower() == 'true'
    CORS_ORIGINS = [o.strip() for o in os.environ.get('CORS_ORIGINS', '').split(',') if o.strip()] if os.environ.get('CORS_ORIGINS') else []

    # Hidden invite tokens for registration (no public signup)
    ALUMNO_INVITE_TOKEN = os.environ.get('ALUMNO_INVITE_TOKEN', 'ca2d949f-5cd2-4785-918e-205d6566f4e7')
    PROFESOR_INVITE_TOKEN = os.environ.get('PROFESOR_INVITE_TOKEN', 'ef4a3a25-0214-4581-97dc-5104bb06c748')


class DevelopmentConfig(Config):
    """Development config — MySQL by default, SQLite only with USE_SQLITE=true."""
    DEBUG = True
    ENV = 'development'

    if not os.environ.get('JWT_SECRET_KEY'):
        logger.warning("Using dev-only JWT_SECRET_KEY fallback; set JWT_SECRET_KEY in env for any shared env.")
    if not os.environ.get('SECRET_KEY'):
        logger.warning("Using dev-only SECRET_KEY fallback; set SECRET_KEY in env for any shared env.")
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', _DEV_JWT_FALLBACK)
    SECRET_KEY = os.environ.get('SECRET_KEY', _DEV_SECRET_FALLBACK)

    _use_sqlite = os.environ.get('USE_SQLITE', 'false').lower() == 'true'
    _db_url = os.environ.get('DATABASE_URL')
    if _use_sqlite:
        if _db_url and _db_url.startswith('sqlite'):
            SQLALCHEMY_DATABASE_URI = _db_url
        else:
            # Windows local path for explicit SQLite fallback
            _db_path = r'C:\Users\Dario\Desktop\portal de alumnos\backend\instance\portal.db'
            SQLALCHEMY_DATABASE_URI = f'sqlite:///{_db_path}'
    elif _db_url:
        SQLALCHEMY_DATABASE_URI = _db_url
    else:
        _parts = _mysql_parts()
        if not _parts['password']:
            _parts['password'] = _DEV_MYSQL_PASSWORD_FALLBACK
        SQLALCHEMY_DATABASE_URI = _build_mysql_uri(**_parts)

    SQLALCHEMY_ECHO = False


class ProductionConfig(Config):
    """Production config — MySQL from env, secrets required (no hardcoded fallbacks)."""
    DEBUG = False
    ENV = 'production'

    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    SECRET_KEY = os.environ.get('SECRET_KEY')

    _database_url = os.environ.get('DATABASE_URL')
    if _database_url:
        SQLALCHEMY_DATABASE_URI = _database_url
    else:
        # NOTE: missing MYSQL_PASSWORD is rejected in validate(), not here,
        # so importing this module never crashes dev/test tooling.
        MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
        MYSQL_PORT = os.environ.get('MYSQL_PORT', '3306')
        MYSQL_USER = os.environ.get('MYSQL_USER', 'portal_user')
        MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
        MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'portal')
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@"
            f"{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
        )

    def __init__(self):
        if not self.JWT_SECRET_KEY:
            raise RuntimeError("JWT_SECRET_KEY missing: set it in the environment (>=32 chars)")
        if not self.SECRET_KEY:
            raise RuntimeError("SECRET_KEY missing: set it in the environment (>=32 chars)")

    @classmethod
    def validate(cls):
        """Validate required prod secrets. Called by get_config (from_object never runs __init__)."""
        if not cls.JWT_SECRET_KEY or cls.JWT_SECRET_KEY in (_DEV_JWT_FALLBACK,):
            raise RuntimeError("JWT_SECRET_KEY missing: set it in the environment (>=32 chars)")
        if not cls.SECRET_KEY or cls.SECRET_KEY in (_DEV_SECRET_FALLBACK,):
            raise RuntimeError("SECRET_KEY missing: set it in the environment (>=32 chars)")
        uri = getattr(cls, 'SQLALCHEMY_DATABASE_URI', '') or ''
        if uri.startswith('sqlite'):
            raise RuntimeError("Production refuses SQLite: set DATABASE_URL or MYSQL_* for MySQL")
        if not cls._database_url and not os.environ.get('MYSQL_PASSWORD'):
            raise RuntimeError("MYSQL_PASSWORD missing: set it in the environment (no default in production)")


class TestingConfig(Config):
    """Test config"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False
    # >=32 chars to avoid InsecureKeyLengthWarning in test runs
    SECRET_KEY = 'test-secret-key-32-chars-long-abcdef1234567890abcd'
    JWT_SECRET_KEY = 'test-jwt-secret-key-32-chars-long-abcdef1234567890ab'


# Config map by environment
config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}


def get_config():
    """Get the config class for the current environment."""
    env = os.environ.get('FLASK_ENV', 'development')
    config = config_by_name.get(env, DevelopmentConfig)
    if config is ProductionConfig:
        ProductionConfig.validate()
    return config
