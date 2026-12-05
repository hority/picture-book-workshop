"""Purpose-bound PDF bearer links for workshop take-home downloads.

Links expire seven days after issue, independently of the magic-login session.
Anyone holding a link can download that one book; never send it to QR vendors.
"""
from flask import abort, current_app, jsonify, request, url_for
from flask_login import current_user
from itsdangerous import BadData, URLSafeTimedSerializer

PDF_SHARE_MAX_AGE = 7 * 24 * 60 * 60
PDF_SHARE_SALT = "picturebook-pdf-share-v1"


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=PDF_SHARE_SALT)


def _get_book(key):
    from server.models import PictureBook
    return PictureBook.query.filter_by(key=key).first()


def _owns_book(book):
    return bool(current_user.is_authenticated and (
        current_user.id == "admin" or book.user_key == current_user.key
    ))


def is_valid_pdf_share_token(key, token):
    if not token:
        return False
    try:
        data = _serializer().loads(token, max_age=PDF_SHARE_MAX_AGE)
    except BadData:
        return False
    return (isinstance(data, dict) and data.get("purpose") == "pdf-download"
            and type(data.get("book_key")) is int and data["book_key"] == key)


def require_pdf_access(key):
    """Authorize before rendering or reading any PDF data."""
    book = _get_book(key)
    if book is None:
        abort(404)
    if _owns_book(book) or is_valid_pdf_share_token(key, request.args.get("token")):
        return book
    # Same response for a missing book and an inaccessible book.
    abort(404)


def picturebook_share(key):
    """Issue links only to an authenticated owner or administrator."""
    if not current_user.is_authenticated:
        abort(401)
    book = _get_book(key)
    if book is None or not _owns_book(book):
        abort(404)
    token = _serializer().dumps({"purpose": "pdf-download", "book_key": key})
    response = jsonify({
        "portrait": url_for("aibook.export_pdf", key=key, token=token, _external=True),
        "landscape": url_for("aibook.export_pdf_landscape_route", key=key, token=token, _external=True),
        "expires_in": PDF_SHARE_MAX_AGE,
    })
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
