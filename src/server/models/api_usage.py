from server import db, ma
from datetime import datetime

class ApiUsage(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False)
    model = db.Column(db.String, nullable=False)
    prompt_tokens = db.Column(db.Integer, nullable=False)
    completion_tokens = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), server_default=db.func.now())

class ApiUsageSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = ApiUsage
        load_instance = True
