from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect, CSRFError

from config import Config
from .services.supabase_service import SupabaseRepository

csrf = CSRFProtect()


def create_app(config_class=Config, repository=None):
    config_class.validate()
    # public/static funciona localmente con Flask y como CDN estático en Vercel.
    flask_app = Flask(__name__, static_folder="../public/static", static_url_path="/static")
    flask_app.config.from_object(config_class)
    csrf.init_app(flask_app)
    flask_app.extensions["repository"] = repository or SupabaseRepository(
        flask_app.config["SUPABASE_URL"], flask_app.config["SUPABASE_SERVICE_ROLE_KEY"]
    )

    from .blueprints.auth.routes import bp as auth_bp
    from .blueprints.admin.routes import bp as admin_bp
    from .blueprints.inventario.routes import bp as inventario_bp
    from .blueprints.ventas.routes import bp as ventas_bp
    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(admin_bp)
    flask_app.register_blueprint(inventario_bp)
    flask_app.register_blueprint(ventas_bp)

    @flask_app.errorhandler(403)
    def forbidden(_error):
        return render_template("errores/403.html"), 403

    @flask_app.errorhandler(404)
    def not_found(_error):
        return render_template("errores/404.html"), 404

    @flask_app.errorhandler(500)
    def internal_error(error):
        original = getattr(error, "original_exception", None)
        if original is not None:
            flask_app.logger.error(
                "Error interno no controlado",
                exc_info=(type(original), original, original.__traceback__),
            )
        return render_template("errores/500.html"), 500

    @flask_app.errorhandler(CSRFError)
    def csrf_error(error):
        return render_template("errores/403.html", detalle=f"Solicitud inválida: {error.description}"), 400

    return flask_app
