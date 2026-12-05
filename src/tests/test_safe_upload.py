"""Offline defensive checks for the upload decoder."""
from io import BytesIO
from unittest.mock import patch

from PIL import Image
from werkzeug.datastructures import FileStorage

from tests.test_authorization import AuthorizationFixture  # sets dummy AI credentials
from server.views import InvalidImageUpload, open_uploaded_image


def upload(format="PNG"):
    stream = BytesIO()
    Image.new("RGB", (10, 10)).save(stream, format=format)
    stream.seek(0)
    return FileStorage(stream=stream, filename="image.png")


def test_allowed_image_converts_to_rgba():
    assert open_uploaded_image(upload()).mode == "RGBA"


def test_image_above_decoded_pixel_limit_is_rejected():
    import pytest
    with patch("server.views.MAX_UPLOAD_IMAGE_PIXELS", 99):
        with pytest.raises(InvalidImageUpload):
            open_uploaded_image(upload())


def test_unsupported_format_is_rejected_by_content():
    import pytest
    with pytest.raises(InvalidImageUpload):
        open_uploaded_image(upload("PPM"))
