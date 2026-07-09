from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from flask_talisman import Talisman
from config import Config

db = SQLAlchemy()
csrf = CSRFProtect()
talisman = Talisman()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    csrf.init_app(app)
    talisman.init_app(app, content_security_policy=None, force_https=False, session_cookie_secure=False)
    
    from app.routes import main
    app.register_blueprint(main)
    
    from app.utils import inject_globals
    app.context_processor(inject_globals)
    
    return app
