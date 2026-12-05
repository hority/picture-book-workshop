from server import begin_transaction, db 
from server import ma

class Page(db.Model):
    key = db.Column(db.Integer, primary_key=True)
    book_key = db.Column(db.Integer, db.ForeignKey('picture_book.key'), nullable=False)
    page_number = db.Column(db.String)
    story = db.Column(db.String)
    prompt = db.Column(db.String)
    image_url = db.Column(db.String)

    @classmethod
    def get_list(cls, book_key):
        result = db.session.query(
            Page
        ).filter(
            Page.book_key==book_key
        ).order_by(
            Page.page_number.asc()
        ).all()
        return PageSchema(many=True).dump(result)

    @classmethod
    def get(cls, key):
        result = db.session.query(Page).filter_by(key=key).first()
        return PageSchema().dump(result) if result else None

    @classmethod
    def update(cls, key, story=None, prompt=None, image_url=None):
        with begin_transaction() as ctx:
            page = ctx.query(Page).filter_by(key=key).first()
            if story is not None:
                page.story = story
            if prompt is not None:
                page.prompt = prompt
            if image_url is not None:
                page.image_url = image_url
            ctx.commit()
            return PageSchema().dump(page)

    @classmethod
    def insert(cls, book_key, page_number, story='', prompt='', image_url=''):
        """Insert a new page and shift subsequent pages."""
        with begin_transaction() as ctx:
            # Shift existing pages to make room
            pages = (
                ctx.query(Page)
                .filter(Page.book_key == book_key, Page.page_number >= str(page_number))
                .order_by(Page.page_number.desc())
                .all()
            )
            for p in pages:
                p.page_number = str(int(p.page_number) + 1)

            page = Page(
                book_key=book_key,
                page_number=str(page_number),
                story=story,
                prompt=prompt,
                image_url=image_url,
            )
            ctx.add(page)
            ctx.commit()
            return PageSchema().dump(page)

    @classmethod
    def delete(cls, key):
        """Delete a page and shift remaining pages."""
        with begin_transaction() as ctx:
            page = ctx.query(Page).filter_by(key=key).first()
            if not page:
                return None
            book_key = page.book_key
            page_number = int(page.page_number)
            ctx.delete(page)
            # Shift pages after the deleted one
            pages = (
                ctx.query(Page)
                .filter(Page.book_key == book_key, Page.page_number > str(page_number))
                .order_by(Page.page_number.asc())
                .all()
            )
            for p in pages:
                p.page_number = str(int(p.page_number) - 1)
            ctx.commit()
            return True

class PageSchema(ma.SQLAlchemyAutoSchema):
    """ユーザーのシリアライズ用""" 
    class Meta:
        model = Page
        load_instance = True
