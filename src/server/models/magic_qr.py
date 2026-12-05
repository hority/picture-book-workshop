from __future__ import annotations

from datetime import datetime
from uuid import uuid4
import secrets
import string
from typing import Optional
from server import db


class MagicQRCode(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(8), unique=True, nullable=False)
    title = db.Column(db.String, nullable=True)
    start_at = db.Column(db.DateTime(timezone=True), nullable=False)
    end_at = db.Column(db.DateTime(timezone=True), nullable=False)

    @classmethod
    def _generate_unique_slug(cls, length: int = 8) -> str:
        chars = string.ascii_letters + string.digits
        for _ in range(100):
            slug = "".join(secrets.choice(chars) for _ in range(length))
            if not cls.query.filter_by(slug=slug).first():
                return slug
        raise RuntimeError("Unable to generate unique slug")

    @classmethod
    def create(cls, start_at: datetime, end_at: datetime, title: Optional[str] = None):
        qr = MagicQRCode(
            slug=cls._generate_unique_slug(),
            start_at=start_at,
            end_at=end_at,
            title=title,
        )
        db.session.add(qr)
        db.session.commit()
        return qr

    @classmethod
    def delete(cls, key: int):
        qr = cls.query.get(key)
        if not qr:
            return
        for mu in qr.users:
            if mu.user:
                db.session.delete(mu.user)
            db.session.delete(mu)
        db.session.delete(qr)
        db.session.commit()

    @classmethod
    def update(
        cls,
        key: int,
        title: Optional[str] = None,
        start_at: Optional[datetime] = None,
        end_at: Optional[datetime] = None,
    ):
        qr = cls.query.get(key)
        if not qr:
            return None
        if title is not None:
            qr.title = title
        if start_at is not None:
            qr.start_at = start_at
        if end_at is not None:
            qr.end_at = end_at
        db.session.commit()
        return qr

    @classmethod
    def get_by_slug(cls, slug: str):
        return db.session.query(MagicQRCode).filter_by(slug=slug).first()


class MagicUser(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    qr_key = db.Column(db.Integer, db.ForeignKey("magic_qr_code.key"), nullable=False)
    user_key = db.Column(db.Integer, db.ForeignKey("user.key"), nullable=False)
    user_id = db.Column(db.String, nullable=False)
    # Keep the SQL column name for existing deployments. The v2 value is a
    # unique revocation nonce; it is not an account password or bearer token.
    ticket_nonce = db.Column("password", db.String, nullable=False)

    qr = db.relationship("MagicQRCode", backref="users")
    user = db.relationship("User")

    @staticmethod
    def new_ticket_nonce():
        return "v2:" + secrets.token_urlsafe(32)

    @property
    def has_current_ticket_nonce(self):
        # Legacy rows contain old login passwords in the same database column.
        return self.ticket_nonce.startswith("v2:") and len(self.ticket_nonce) == 46

    @classmethod
    def create(cls, qr_key: int, user_key: int, user_id: str):
        mu = MagicUser(
            qr_key=qr_key, user_key=user_key, user_id=user_id,
            ticket_nonce=cls.new_ticket_nonce(),
        )
        db.session.add(mu)
        db.session.commit()
        return mu
