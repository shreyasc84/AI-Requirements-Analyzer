from flask import Flask, render_template
from dotenv import load_dotenv
from sqlalchemy import text
from config import Config
from models.database import db
from routes.api_routes import api_routes

# Load environment variables from .env file
load_dotenv()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    app.register_blueprint(api_routes)

    @app.route('/')
    def index():
        return render_template('index.html')

    with app.app_context():
        db.create_all()
        _ensure_sqlite_columns()

    return app

def _ensure_sqlite_columns():
    """Add new columns to the requirements table if they do not exist (SQLite only)."""
    engine_name = db.engine.dialect.name
    if engine_name != "sqlite":
        return

    result = db.session.execute(text("PRAGMA table_info(requirement)"))
    existing_cols = {row[1] for row in result}

    if "diagram_url" not in existing_cols:
        db.session.execute(text("ALTER TABLE requirement ADD COLUMN diagram_url TEXT"))
    if "plantuml_code" not in existing_cols:
        db.session.execute(text("ALTER TABLE requirement ADD COLUMN plantuml_code TEXT"))

    db.session.commit()

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
