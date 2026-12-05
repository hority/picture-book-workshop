from server import begin_transaction, db 
from server import ma
from server.models.page import Page
from server.models.user import User

class PictureBook(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    user_key = db.Column(db.Integer, db.ForeignKey('user.key'), nullable=False)
    event_key = db.Column(db.Integer, db.ForeignKey('magic_qr_code.key'), nullable=True)
    reuse_consent_key = db.Column(db.Integer, db.ForeignKey('reuse_consent.key'), nullable=True)
    title = db.Column(db.String, nullable=False)
    hero = db.Column(db.String, nullable=False)
    user_story = db.Column(db.String, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), server_default=db.func.now())

    pages = db.relationship('Page', backref='picturebook', order_by='Page.page_number')

    user = db.relationship('User', backref='picturebooks')

    @property
    def is_complete(self) -> bool:
        """Return True if all pages have an image"""
        return all(p.image_url for p in self.pages)

    @classmethod
    def get(cls, key):
        result = db.session.query(
            PictureBook
        ).filter(
            PictureBook.key==key
        ).first()
        return PictureBookSchema().dump(result)

    @classmethod
    def get_list(cls, user_key):
        result = db.session.query(
            PictureBook,
        ).filter(
            PictureBook.user_key==user_key
        ).order_by(
            PictureBook.created_at.desc(),
        ).all()
        return PictureBookSchema(many=True).dump(result)

    @classmethod
    def get_list_all(cls, include_deleted=False):
        query = db.session.query(PictureBook)
        if not include_deleted:
            # 削除済みでないユーザーの絵本のみを取得
            query = query.join(User).filter(User.status == 1)
        result = query.order_by(PictureBook.created_at.desc()).all()
        return PictureBookSchema(many=True).dump(result)

    @classmethod
    def get_latest_title(cls, user_key: int):
        """指定ユーザーの最新絵本タイトルを取得"""
        pb = (
            db.session.query(PictureBook)
            .filter_by(user_key=user_key)
            .order_by(PictureBook.created_at.desc())
            .first()
        )
        return pb.title if pb else None

    @classmethod
    def add(cls, user_key, title, hero, user_story, page_info):
        from server.models.magic_qr import MagicUser
        from server.reuse_consent import POLICY_VERSION, latest_consent
        link = MagicUser.query.filter_by(user_key=user_key).first()
        consent = latest_consent(user_key, link.qr_key) if link else None
        if consent and consent.policy_version != POLICY_VERSION:
            consent = None
        with begin_transaction() as ctx:
            picture_book = PictureBook(
                event_key=link.qr_key if link else None,
                reuse_consent_key=consent.key if consent else None,
                user_key=user_key,
                title=title,
                hero=hero,
                user_story=user_story,
            )
            ctx.add(picture_book)
            ctx.commit()
            key = picture_book.key
            # 表紙
            ctx.add(Page(
                book_key=key,
                page_number=0,
                story='',
                prompt=f"{hero}",
                image_url='',
            ))
            # ページの追加
            for i in range(1, 5):
                page = Page(
                    book_key=key,
                    page_number=i,
                    story=page_info.get(f'story{i}', '').replace(' 、 ', '、').replace(' 。 ', '。').replace(' 。', '。'),
                    prompt='',
                    image_url='',
                )
                ctx.add(page)
            return PictureBookSchema().dump(picture_book)

    @classmethod
    def update(cls, key, title = None, hero = None, user_story = None):
        with begin_transaction() as ctx:
            picture_book = ctx.query(PictureBook).filter_by(key=key).first()
            if title is not None:
                picture_book.title = title
            if hero is not None:
                picture_book.hero = hero
            if user_story is not None:
                picture_book.user_story = user_story
            ctx.commit()
            return PictureBookSchema().dump(picture_book)

    @classmethod
    def update_with_page_stories(
        cls,
        key,
        hero,
        stories_by_page_key,
        title=None,
        user_story=None,
    ):
        """Atomically update the hero, story summary, cover prompt, and page stories."""
        with begin_transaction() as ctx:
            picture_book = ctx.query(PictureBook).filter_by(key=key).first()
            if picture_book is None:
                return None

            if title is not None:
                picture_book.title = title
            picture_book.hero = hero
            if user_story is not None:
                picture_book.user_story = user_story

            pages = ctx.query(Page).filter_by(book_key=key).all()
            pages_by_key = {page.key: page for page in pages}
            if not set(stories_by_page_key).issubset(pages_by_key):
                raise ValueError("Story rewrite referenced a page outside the picture book")

            for page_key, story in stories_by_page_key.items():
                pages_by_key[page_key].story = story

            for page in pages:
                if str(page.page_number) == "0":
                    page.prompt = hero

            ctx.commit()
            return PictureBookSchema().dump(picture_book)

    @classmethod
    def update_story_pages(cls, key, stories_by_page_key, user_story=None):
        """Atomically update selected page stories and optionally the story summary."""
        with begin_transaction() as ctx:
            picture_book = ctx.query(PictureBook).filter_by(key=key).first()
            if picture_book is None:
                return None

            pages = ctx.query(Page).filter_by(book_key=key).all()
            pages_by_key = {page.key: page for page in pages}
            if not set(stories_by_page_key).issubset(pages_by_key):
                raise ValueError("Story rewrite referenced a page outside the picture book")

            for page_key, story in stories_by_page_key.items():
                pages_by_key[page_key].story = story
            if user_story is not None:
                picture_book.user_story = user_story

            ctx.commit()
            return PictureBookSchema().dump(picture_book)

class PictureBookSchema(ma.SQLAlchemyAutoSchema):
    """ユーザーのシリアライズ用""" 
    class Meta:
        model = PictureBook
        load_instance = True

    user = ma.Nested('UserSchema')
    pages = ma.Nested('PageSchema', many=True)
    is_complete = ma.Method('get_is_complete')

    def get_is_complete(self, obj):
        return obj.is_complete

