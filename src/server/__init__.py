"""
The flask application package.
"""
import os
import logging
from pathlib import Path
from flask import Flask, abort, current_app, jsonify, redirect, request, url_for

# Register HEIF/HEIC support if pillow-heif is available
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    logging.getLogger(__name__).info("pillow-heif registered for HEIC support")
except Exception as e:
    logging.getLogger(__name__).debug(f"pillow-heif not available: {e}")
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
env_file = Path(__file__).parent.parent / '.env'
if env_file.exists():
    print(f"Loading environment variables from {env_file}")
    load_dotenv(env_file, override=False)


# configure app
app = Flask(__name__, instance_relative_config=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Set default configuration
app.config.update(
    URL_PREFIX='',
    SYSTEM_VERSION='1.0.0',
    SECRET_KEY=None,
    HIDE_PAGE_CONTROLS=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE', '0') == '1',
    REMEMBER_COOKIE_SECURE=os.getenv('COOKIE_SECURE', '0') == '1',
    REMEMBER_COOKIE_SAMESITE='Lax',
)

# Try to load instance config if it exists
try:
    app.config.from_pyfile('config.cfg')
except FileNotFoundError:
    # Instance config file doesn't exist, use defaults
    pass

# Override config with environment variables
if os.getenv('SECRET_KEY'):
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')


@app.before_request
def require_secure_session_secret():
    """Fail closed instead of accepting forgeable production sessions."""
    secret = current_app.config.get('SECRET_KEY')
    known_placeholders = {
        'dev-secret-key-change-in-production',
        'your-secret-key-change-in-production',
        'your-very-secure-secret-key',
    }
    if not current_app.testing and (
        not isinstance(secret, (str, bytes))
        or len(secret) < 32
        or secret in known_placeholders
        or (isinstance(secret, bytes) and secret.decode('utf-8', errors='replace') in known_placeholders)
    ):
        return jsonify({'error': 'A secure application secret must be configured'}), 503

# Database configuration based on environment variables
database_url = os.getenv('DATABASE_URL')
if not database_url:
    # Default to SQLite for development/CI
    database_url = f"sqlite:///{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ai_picturebook.db')}"

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Cache directory configuration
cache_dir = os.getenv('CACHE_DIR', '/tmp/ai-picture-book-cache')
app.config['CACHE_DIR'] = cache_dir

# Maximum allowed payload size (in bytes) for uploads
app.config['MAX_CONTENT_LENGTH'] = int(
    os.getenv('MAX_CONTENT_LENGTH', 32 * 1024 * 1024)
)

# configure SQLAlchemy
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.pool import NullPool
from sqlalchemy import event
from sqlalchemy.engine import Engine
from urllib.parse import urlparse

# 既存: NullPool を維持（マルチプロセス想定）
engine_options = {"poolclass": NullPool}

# SQLite のときだけ connect_args を追加
parsed = urlparse(database_url)
is_sqlite = database_url.startswith("sqlite:")

if is_sqlite:
    engine_options["connect_args"] = {
        "check_same_thread": False,  # マルチスレッドで同一接続を扱う場合に必要
        "timeout": 3.0,              # busy_timeout (秒)
        # "isolation_level": None,   # 自動コミットにしたい場合のみ
    }

# SQLite接続時のPRAGMA設定（アプリケーションコンテキストに依存しない）
@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_conn, _):
    # pysqlite だけ対象にする
    if dbapi_conn.__class__.__module__.startswith("sqlite3"):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;")  # WALモードの有効化
        cur.execute("PRAGMA synchronous=NORMAL;")  # SSD想定の同期レベル
        cur.execute("PRAGMA busy_timeout=3000;")  # 3秒のタイムアウト設定
        cur.close()

db = SQLAlchemy(app, engine_options=engine_options, session_options={"expire_on_commit": False})

from contextlib import contextmanager
from sqlalchemy import exc
@contextmanager
def begin_transaction():
    # DBセッション、トランザクションの管理用
    try:
        session = db.session
        yield session
        session.commit()
    except (AssertionError, exc.IntegrityError) as err:
        session.rollback()
        logger.error(f"Database integrity error: {err}")
        abort(409, err)
    except Exception as err:
        session.rollback()
        logger.error(f"Database transaction error: {err}")
        abort(500, err)
    finally:
        session.close()

# configure Marchmallow
from flask_marshmallow import Marshmallow
ma = Marshmallow(app)

# configure LoginManager
from flask_login import LoginManager
login_manager = LoginManager()
login_manager.login_view = "aibook.login"
login_manager.init_app(app)

@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith(current_app.config.get("URL_PREFIX", "") + "/api/"):
        return jsonify({"error": "Authentication required"}), 401
    return redirect(url_for("aibook.login"))

from server.models import User
@login_manager.user_loader
def load_user(user_id):
    """user loader"""
    return db.session.query(User).filter_by(id=user_id, status=1).first()

from server.views import app as APP_views
app.register_blueprint(APP_views, url_prefix=app.config["URL_PREFIX"])

