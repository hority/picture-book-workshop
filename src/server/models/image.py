from server import begin_transaction, db 
from server import ma
import base64
import uuid

class Image(db.Model):
    key = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    prompt = db.Column(db.String, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), server_default=db.func.now())

    @classmethod
    def get_user_list(cls, user_key):
        result = db.session.query(
            Image
        ).filter(
            Image.user_key == user_key
        ).order_by(
            Image.created_at.desc()
        ).all()
        return [x.key for x in result]

    @classmethod
    def get_list(cls, keys):
        result = db.session.query(
            Image
        ).filter(
            Image.key.in_(keys)
        ).all()
        images_dict = {x.key: x for x in result}
        sorted_images = [images_dict[key] for key in keys if key in images_dict]
        return [x.data for x in sorted_images]

    @classmethod
    def add(cls, user_key, b64_image, prompt):
        # convert b64 to binary
        with begin_transaction() as ctx:
            new_image = Image(
                user_key=user_key,
                data=base64.b64decode(b64_image),
                prompt=prompt,
            )
            ctx.add(new_image)
            ctx.commit()
            return new_image.key

    @classmethod
    def get(cls, key):
        return Image.query.get(key)
