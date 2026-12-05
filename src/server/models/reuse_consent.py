"""Append-only declarations, linked to authors, events and exported PDF bytes."""
from datetime import datetime, timezone
from server import db


class ReuseConsent(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False, index=True)
    qr_key = db.Column(db.Integer, db.ForeignKey('magic_qr_code.key'), nullable=False, index=True)
    decision = db.Column(db.String(16), nullable=False)
    policy_version = db.Column(db.String(40), nullable=False)
    policy_text = db.Column(db.Text, nullable=False)
    event_title = db.Column(db.String, nullable=False)
    source = db.Column(db.String(32), nullable=False, default='participant_screen')
    recorded_by_user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False)
    guardian_attested = db.Column(db.Boolean, nullable=False, default=False)
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False,
                            default=lambda: datetime.now(timezone.utc))

    __table_args__ = (db.CheckConstraint(
        "decision IN ('accepted', 'declined', 'unknown')", name='valid_reuse_decision'),)


class ConsentPdfExport(db.Model):
    key = db.Column(db.String(36), primary_key=True)
    book_key = db.Column(db.Integer, db.ForeignKey('picture_book.key'), nullable=False, index=True)
    # Immutable JSON includes both the creation-time declaration and the latest
    # declaration at export. PDF bytes travel with this record in the ZIP.
    manifest_json = db.Column(db.Text, nullable=False)
    pdf_sha256 = db.Column(db.String(64), nullable=False)
    recorded_at = db.Column(db.DateTime(timezone=True), nullable=False,
                            default=lambda: datetime.now(timezone.utc))
