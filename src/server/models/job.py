import uuid
from server import db, ma, begin_transaction

class Job(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    book_id = db.Column(db.Integer, db.ForeignKey('picture_book.key'), nullable=False)
    status = db.Column(db.String(20), default='pending')
    progress = db.Column(db.Float, default=0.0)
    message = db.Column(db.String)
    download_url = db.Column(db.String)
    created_at = db.Column(db.DateTime(timezone=True), server_default=db.func.now())

class JobSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Job
        load_instance = True
