from .reuse_consent import ReuseConsent, ConsentPdfExport
from .user import User
from .picturebook import PictureBook
from .page import Page
from .image import Image
from .magic_qr import MagicQRCode, MagicUser
from .api_usage import ApiUsage
from .job import Job
from .image_style import ImageStyle
from .ai_runtime_setting import AIRuntimeSetting
from server import app
import secrets

def create_event(user_count):
    """Create individually credentialed, non-admin workshop accounts."""
    if not 1 <= user_count <= 100:
        raise ValueError("user_count must be between 1 and 100")
    with app.app_context():
        from server import db
        issued = []
        for _ in range(user_count):
            user_id = 'u' + secrets.token_hex(6)
            password = secrets.token_urlsafe(24)
            user = User(id=user_id, name=user_id)
            user.set_password(password)
            db.session.add(user)
            issued.append((user_id, password))
        db.session.commit()
        return issued

def initialize(admin_password):
    """Initialize a new schema without dropping, clearing, or reseeding existing data."""
    if len(admin_password) < 12:
        raise ValueError("admin password must contain at least 12 characters")
    with app.app_context():
        from server import db
        from sqlalchemy import inspect
        tables = inspect(db.engine).get_table_names()
        if tables:
            if tables == ['alembic_version']:
                raise ValueError("database has migration metadata but no schema")
            raise ValueError("database is not empty; use migrations rather than init-db")
        fresh = True
        db.create_all()
        admin = User(id='admin', name='Administrator')
        admin.set_password(admin_password)
        db.session.add(admin)
        default_styles = [
            {'name': 'なし', 'prompt_addition': '', 'sort_order': 1},
            {'name': 'アニメ', 'prompt_addition': '日本のアニメ風', 'sort_order': 2},
            {'name': 'しゃしん', 'prompt_addition': '実写', 'sort_order': 3},
            {'name': 'えのぐ', 'prompt_addition': '柔らかい雰囲気の水彩イラスト', 'sort_order': 4},
            {'name': 'クレヨン', 'prompt_addition': 'クレヨン画', 'sort_order': 5},
            {'name': 'ぬりえ', 'prompt_addition': '白黒、線画、塗り絵用', 'sort_order': 6}
        ]
        
        if db.session.scalar(db.select(ImageStyle.id).limit(1)) is None:
            for style_data in default_styles:
                db.session.add(ImageStyle(**style_data, image_url=None, is_active=True))
        db.session.commit()
        return fresh
