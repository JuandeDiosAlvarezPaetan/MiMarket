import os


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY")
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    APP_ENV = os.getenv("APP_ENV", "production")
    DEBUG = APP_ENV == "development"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = APP_ENV == "production"
    WTF_CSRF_TIME_LIMIT = 3600

    @classmethod
    def validate(cls):
        missing = [name for name in ("SECRET_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY") if not getattr(cls, name)]
        if missing:
            env_names = {"SECRET_KEY": "FLASK_SECRET_KEY", "SUPABASE_URL": "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY": "SUPABASE_SERVICE_ROLE_KEY"}
            raise RuntimeError("Faltan variables de entorno obligatorias: " + ", ".join(env_names[x] for x in missing))


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SECRET_KEY = "test-only-secret"
    SUPABASE_URL = "https://test.supabase.co"
    SUPABASE_SERVICE_ROLE_KEY = "test-service-key"
    SESSION_COOKIE_SECURE = False

    @classmethod
    def validate(cls):
        return None
