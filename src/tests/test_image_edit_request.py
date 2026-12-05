"""Exercise the image modal's request through Flask, the SDK and multipart encoding."""
import base64
from email.parser import BytesParser
from email.policy import default
import io
import unittest
from unittest.mock import patch

import httpx
from openai import OpenAI
from PIL import Image as PILImage

from server import db
from server.models import Image
from tests.test_authorization import AuthorizationFixture


class TestImageEditRequest(AuthorizationFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.sign_in(self.owner)
        output = io.BytesIO()
        PILImage.new("RGB", (1024, 1024), "blue").save(output, format="PNG")
        self.encoded_output = base64.b64encode(output.getvalue()).decode("ascii")
        self.requests = []

    def provider(self, request):
        """Emulate the documented provider contract, without a paid/network call."""
        self.assertEqual(request.url.path, "/v1/images/edits")
        message = BytesParser(policy=default).parsebytes(
            b"Content-Type: " + request.headers["content-type"].encode("ascii")
            + b"\r\n\r\n" + request.read()
        )
        fields = {
            part.get_param("name", header="content-disposition"):
                part.get_payload(decode=True)
            for part in message.iter_parts()
        }
        self.requests.append(fields)
        if fields["model"].startswith(b"gpt-image-2") and "input_fidelity" in fields:
            return httpx.Response(400, json={"error": {
                "message": "The model 'gpt-image-2' does not support the 'input_fidelity' parameter.",
                "type": "image_generation_user_error", "param": "input_fidelity",
                "code": "invalid_input_fidelity_model",
            }})
        return httpx.Response(200, json={
            "created": 1, "data": [{"b64_json": self.encoded_output}],
        })

    def edit(self, image_key, *, coordinates=True):
        body = {"prompt": "たこ", "input_fidelity": "high"}
        if coordinates:
            # The current modal sends zero width/height to mean the whole image.
            body.update(left=0, top=0, width=0, height=0)
        return self.client.post(f"/api/image/{image_key}/edit", json=body)

    def check_model(self, model):
        sdk = OpenAI(
            api_key="test-only-not-a-real-key", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(self.provider)),
        )
        self.addCleanup(sdk.close)
        with patch("server.services.image_service.client", sdk), patch(
            "server.services.image_service.resolve_ai_runtime_settings",
            return_value={"image_model": model, "gpt_image_quality": "low"},
        ), patch("server.views.generate_image_core") as generate:
            first = self.edit(self.image_key)
            self.assertEqual(first.status_code, 200, first.get_json())
            new_key = first.get_json()["key"]
            # A second edit must also work; the original image must stay unchanged.
            second = self.edit(new_key, coordinates=False)
            self.assertEqual(second.status_code, 200, second.get_json())
            generate.assert_not_called()

        self.assertEqual(len(self.requests), 2)
        self.assertEqual(Image.query.count(), 3)
        self.assertNotEqual(second.get_json()["key"], new_key)
        for index, fields in enumerate(self.requests):
            self.assertEqual(fields["model"].decode(), model)
            self.assertIn("たこ", fields["prompt"].decode())
            with PILImage.open(io.BytesIO(fields["image"])) as reference:
                self.assertEqual(reference.format, "PNG")
                self.assertEqual(reference.size, (2, 2) if index == 0 else (512, 512))
                self.assertEqual(
                    reference.convert("RGB").getpixel((0, 0)),
                    (255, 255, 255) if index == 0 else (0, 0, 255),
                )
            if model.startswith("gpt-image-2"):
                self.assertNotIn("input_fidelity", fields)
            else:
                self.assertEqual(fields["input_fidelity"], b"high")
        db.session.expire_all()
        self.assertEqual(Image.get(self.image_key).data, self.png)
        for key in (new_key, second.get_json()["key"]):
            edited = Image.get(key)
            self.assertEqual(edited.user_key, self.owner.key)
            self.assertEqual(edited.prompt, "たこ")
            with PILImage.open(io.BytesIO(edited.data)) as image:
                self.assertEqual(image.size, (512, 512))

    def test_modal_reference_image_edit_with_gpt_image_2(self):
        self.check_model("gpt-image-2")

    def test_modal_reference_image_edit_with_dated_gpt_image_2(self):
        self.check_model("gpt-image-2-2026-04-21")

    def test_modal_reference_image_edit_with_gpt_image_1_5(self):
        self.check_model("gpt-image-1.5")
