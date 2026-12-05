from server import db 
from server import ma
from hashlib import sha512
from hmac import compare_digest
from werkzeug.security import check_password_hash, generate_password_hash

class User(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    id = db.Column(db.String, unique=True, nullable=False)
    name = db.Column(db.String, nullable=False)
    password = db.Column(db.String(128), nullable=False,)  # PBKDF2; legacy SHA-512 is migrated at login
    status = db.Column(db.Integer, nullable=False, default=1)

    @property
    def is_authenticated(self):
        return True
    
    @property
    def is_active(self):
        return self.status in (None, 1)

    @property
    def is_anonymous(self):
        return False

    def get_id(self):
        return self.id

    def set_password(self, new_password):
        self.password = generate_password_hash(
            new_password, method="pbkdf2:sha256:600000", salt_length=16
        )

    def is_password_correct(self, password):
        if not isinstance(password, str) or not password or len(password) > 1024:
            return False
        if self.password.startswith("pbkdf2:sha256:"):
            return check_password_hash(self.password, password)
        return self._is_legacy_hash() and compare_digest(
            self.password, self._legacy_hash(password)
        )

    def _is_legacy_hash(self):
        return len(self.password) == 128 and all(c in "0123456789abcdef" for c in self.password)

    @staticmethod
    def _legacy_hash(password):
        return sha512(('sartransfer-password-salt2023#' + password).encode('utf-8')).hexdigest()

    @classmethod
    def add(cls, id, name, password):
        # ユーザーの追加
        user = User(id=id, name=name)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    @classmethod
    def update(cls, key, id=None, name=None, password=None):
        # ユーザーの更新
        user = db.session.query(User).filter_by(key=key).first()
        if id is not None:
            user.id = id
        if name is not None:
            user.name = name
        if password is not None and password != "":
            user.set_password(password)
        db.session.commit()
        return user

    @classmethod
    def list(cls, include_deleted=False):
        # ユーザーの一覧
        if include_deleted:
            return db.session.query(User).all()
        else:
            return db.session.query(User).filter_by(status=1).all()

    @classmethod
    def auth(cls, id, password):
        # パスワード認証
        user = db.session.query(User).filter_by(id=id, status=1).first()
        if user is not None and user.is_password_correct(password):
            if user._is_legacy_hash():
                user.set_password(password)
                db.session.commit()
            return user
        else:
            return None

class UserSchema(ma.SQLAlchemyAutoSchema):
    """ユーザーのシリアライズ用""" 
    class Meta:
        model = User
        load_instance = True
        exclude = ("password",)

