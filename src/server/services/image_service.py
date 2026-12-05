import os
import io
import base64
import logging
import requests
from io import BytesIO
from PIL import Image as PILImage

from server.models import Image
from .ai_router import router
from . import picturebook_prompts as prompts
from .runtime_settings import DEFAULT_IMAGE_MODEL, resolve_ai_runtime_settings

logger = logging.getLogger(__name__)

# OpenAIクライアントと現在のテキストモデル
class _ConfiguredMediaClient:
    """Resolve the native SDK at first use, not during application boot."""
    def __getattr__(self, name):
        return getattr(router.media._openai, name)


client = _ConfiguredMediaClient()

class ImageGenerator:
    DALLE = "DALLE"
    STABILITY = "STABILITY"
    GPT_IMAGE_2 = "GPT_IMAGE_2"
    # Keep the previous environment value working during deployment.
    GPT_IMAGE_1 = "GPT_IMAGE_1"

    @staticmethod
    def active_generator():
        configured = os.getenv(
            "IMAGE_GENERATOR", ImageGenerator.GPT_IMAGE_2
        ).upper()
        if configured != ImageGenerator.GPT_IMAGE_2:
            logger.warning(
                "IMAGE_GENERATOR=%s is deprecated; using %s",
                configured,
                ImageGenerator.GPT_IMAGE_2,
            )
        return ImageGenerator.GPT_IMAGE_2

    @staticmethod
    def is_gpt_image(generator_type):
        return generator_type.upper() in {
            ImageGenerator.GPT_IMAGE_1,
            ImageGenerator.GPT_IMAGE_2,
        }

    @staticmethod
    def create_image(generator_type, prompt, **kwargs):
        generator_type = generator_type.upper()
        if generator_type == ImageGenerator.DALLE:
            return DALLEGenerator.create_image(prompt, **kwargs)
        elif generator_type == ImageGenerator.STABILITY:
            return StabilityGenerator.create_image(prompt, **kwargs)
        elif ImageGenerator.is_gpt_image(generator_type):
            return GPTImageGenerator.create_image(prompt, **kwargs)
        raise ValueError(f"Unknown generator type: {generator_type}")

    @staticmethod
    def edit_image(generator_type, img, prompt, left, top, width, height, **kwargs):
        generator_type = generator_type.upper()
        if generator_type == ImageGenerator.DALLE:
            return DALLEGenerator.edit_image(
                img, prompt, left, top, width, height, **kwargs
            )
        elif generator_type == ImageGenerator.STABILITY:
            return StabilityGenerator.edit_image(
                img, prompt, left, top, width, height, **kwargs
            )
        elif ImageGenerator.is_gpt_image(generator_type):
            return GPTImageGenerator.edit_image(
                img, prompt, left, top, width, height, **kwargs
            )
        raise ValueError(f"Unknown generator type: {generator_type}")


class DALLEGenerator:
    @staticmethod
    def create_image(prompt, size="1024x1024", model="dall-e-2"):
        response = client.images.generate(
            model=model,
            prompt=prompt,
            n=1,
            size=size,
            response_format="b64_json",
        )
        return response.data[0].b64_json, getattr(response, "usage", None)

    def edit_image(img, prompt, left, top, width, height, input_fidelity=None, **kwargs):
        try:
            logger.info("Using OpenAI DALLE-2 for inpainting")

            # 画像をバッファに保存（マスクは送らない）
            img_buffer = io.BytesIO()
            img.save(img_buffer, format="PNG")
            img_buffer.seek(0)

            logger.debug("Making request to OpenAI DALLE-2 API without mask")
            response = client.images.edit(
                image=("image.png", img_buffer, "image/png"),
                prompt=prompt,
                n=1,
                size="512x512",  # OpenAI DALLE-2は512x512を指定
                response_format="b64_json",
            )
            logger.info("Image editing completed successfully with OpenAI DALLE-2")
            return response.data[0].b64_json, getattr(response, "usage", None)
        except Exception as e:
            logger.error(f"OpenAI API error: {str(e)}")
            raise Exception(f"OpenAI API error: {str(e)}")


def resize_image_to_app_size(b64_image, target_size=(512, 512)):
    """アプリケーション統一サイズにリサイズする処理"""
    if b64_image is None:
        return None

    try:
        # base64からPILImageに変換
        image_data = base64.b64decode(b64_image)
        image = PILImage.open(BytesIO(image_data))

        # リサイズ
        image = image.resize(target_size, PILImage.Resampling.LANCZOS)

        # base64に再エンコード
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")
    except Exception as e:
        logger.error(f"Error resizing image: {str(e)}")
        return b64_image  # エラーの場合は元の画像を返す


def resize_image_for_gpt_image(img):
    """GPT Image用の入力画像前処理（現在は元サイズを維持）。"""
    # リサイズを有効化する場合は以下のコメントを外してください
    # resized_img = img.resize((256, 256), PILImage.Resampling.LANCZOS)
    # logger.debug("Resized image to 256x256 for GPT Image token reduction")
    # return resized_img

    # リサイズを無効化するため、元画像をそのまま返す
    logger.debug("Image resizing disabled for GPT Image")
    return img


class StabilityGenerator:
    @staticmethod
    def create_image(prompt, size="1024x1024", **kwargs):
        # サイズから幅と高さを取得
        width, height = map(int, size.split("x"))

        response = requests.post(
            "https://api.stability.ai/v2beta/stable-image/generate/core",
            headers={
                "authorization": f"Bearer {os.getenv('STABILITY_API_KEY')}",
                "accept": "image/*",
            },
            files={"none": ""},
            data={
                "prompt": prompt,
                "output_format": "png",
                "width": 1024,  # StabilityAIは1024x1024で生成
                "height": 1024,
            },
        )

        if response.status_code == 200:
            # リサイズせずにそのまま base64 エンコードして返す
            return base64.b64encode(response.content).decode("utf-8"), None
        else:
            raise Exception(
                f"Stability AI API error: {str(response.json())}"
            )

    def edit_image(img, prompt, left, top, width, height, input_fidelity=None, **kwargs):
        try:
            logger.info(
                "Using Stability AI SD3.5-medium for image-to-image editing with strength=0.1"
            )

            # 画像をバッファに保存（マスクは作成しない）
            img_buffer = io.BytesIO()
            img.save(img_buffer, format="PNG")
            img_buffer.seek(0)

            logger.debug(
                "Making request to Stability AI SD3 API with image-to-image mode and strength=0.1"
            )
            response = requests.post(
                "https://api.stability.ai/v2beta/stable-image/generate/sd3",
                headers={
                    "authorization": f"Bearer {os.getenv('STABILITY_API_KEY')}",
                    "accept": "image/*",
                },
                files={
                    "image": ("image.png", img_buffer, "image/png"),
                },
                data={
                    "prompt": prompt,
                    "model": "sd3.5-medium",
                    "mode": "image-to-image",
                    "output_format": "png",
                    "strength": 0.1,
                },
            )

            if response.status_code == 200:
                logger.debug(
                    "Successfully received response from Stability AI SD3.5-medium, processing image"
                )
                logger.info(
                    "Image editing completed successfully with Stability AI SD3.5-medium using image-to-image mode"
                )
                # リサイズせずにそのまま base64 エンコードして返す
                return base64.b64encode(response.content).decode("utf-8"), None
            else:
                error_msg = "Unknown error"
                try:
                    error_msg = str(response.json())
                except:
                    error_msg = f"HTTP {response.status_code}: {response.text}"
                logger.error(f"Stability AI API error: {error_msg}")
                raise Exception(f"Stability AI API error: {error_msg}")
        except Exception as e:
            logger.error(f"Stability AI error: {str(e)}")
            raise


class GPTImageGenerator:
    @staticmethod
    def create_image(prompt, size="1024x1024", **kwargs):
        # Preserve the requested scene, including night scenes and art style.
        enhanced_prompt = prompts.image_prompt(prompt)
        logger.info(f"GPT-Image-2 enhanced prompt: '{enhanced_prompt}'")

        runtime_settings = resolve_ai_runtime_settings(router.cfg)
        quality = runtime_settings.get("gpt_image_quality")
        model = runtime_settings.get("image_model") or DEFAULT_IMAGE_MODEL
        result = client.images.generate(
            model=model,
            prompt=enhanced_prompt,
            n=1,
            size=size,
            quality=quality,
            background="opaque",
        )

        return result.data[0].b64_json, getattr(result, "usage", None)

    @staticmethod
    def edit_image(img, prompt, left, top, width, height, input_fidelity=None, **kwargs):
        try:
            logger.info("Using GPT-Image-2 for image editing")
            logger.info(f"GPT-Image-2 edit prompt: '{prompt}'")

            resized_img = resize_image_for_gpt_image(img)

            # リサイズした画像をバッファに保存（マスク画像は送らない）
            img_buffer = io.BytesIO()
            resized_img.save(img_buffer, format="PNG")
            img_buffer.seek(0)

            logger.debug("Making request to GPT-Image-2 API without mask")
            runtime_settings = resolve_ai_runtime_settings(router.cfg)
            quality = runtime_settings.get("gpt_image_quality")
            model = runtime_settings.get("image_model") or DEFAULT_IMAGE_MODEL
            # GPT Image 2 always uses high input fidelity and rejects this field,
            # including on dated snapshots. Older clients still send it by default.
            is_gpt_image_2 = model == "gpt-image-2" or model.startswith("gpt-image-2-")
            extra = (
                {"input_fidelity": input_fidelity}
                if input_fidelity and not is_gpt_image_2 else {}
            )
            result = client.images.edit(
                model=model,
                image=("image.png", img_buffer, "image/png"),
                prompt=prompt,
                n=1,
                size="1024x1024",
                quality=quality,
                background="opaque",
                **({"extra_body": extra} if extra else {})
            )

            logger.info("Image editing completed successfully with GPT-Image-2")
            return result.data[0].b64_json, getattr(result, "usage", None)
        except Exception as e:
            logger.error(f"GPT-Image-2 API error: {str(e)}")
            raise Exception(f"GPT-Image-2 API error: {str(e)}")


def generate_image_core(prompt, user_key):
    logger.info(f"Image generation core - input prompt: '{prompt}'")
    generator_type = ImageGenerator.active_generator()
    logger.info(f"Using image generator: {generator_type}")

    if ImageGenerator.is_gpt_image(generator_type):
        logger.info("GPT Image detected - skipping translation")
        final_prompt = prompt
    else:
        translated_prompt = translate_image_prompt(prompt, user_key=user_key)
        logger.info(f"Image generation core - translated prompt: '{translated_prompt}'")
        final_prompt = translated_prompt

    # ジェネレーターから生成された画像をそのまま返す（リサイズしない）
    b64_img, usage = ImageGenerator.create_image(generator_type, final_prompt)
    if usage is not None and ImageGenerator.is_gpt_image(generator_type):
        from .usage_service import record_api_usage
        image_model = resolve_ai_runtime_settings(router.cfg).get("image_model")
        record_api_usage(user_key, image_model or DEFAULT_IMAGE_MODEL, usage)
    return b64_img


def edit_image_core(image_key, prompt, left, top, width, height, user_key, input_fidelity=None):
    try:
        logger.info(
            f"Starting image edit for key: {image_key}, prompt: '{prompt}', coords: ({left},{top},{width},{height})"
        )

        image = Image.get(image_key)
        if image is None:
            logger.warning(f"Image not found for key: {image_key}")
            return None

        # 環境変数から使用するジェネレーターを取得
        generator_type = ImageGenerator.active_generator()
        logger.info(f"Using image generator: {generator_type}")

        # 画像をPILImageとして読み込む
        logger.debug("Loading image data with PIL")
        img = PILImage.open(io.BytesIO(image.data))
        img = img.convert("RGBA")
        logger.debug(f"Image size: {img.width}x{img.height}")
        # 座標の妥当性チェックと全体選択の処理
        if left < 0 or top < 0 or width <= 0 or height <= 0:
            # 無効な座標の場合は全体選択として扱う
            logger.info("Invalid coordinates detected, using full image selection")
            left, top, width, height = 0, 0, img.width, img.height
        elif left + width > img.width or top + height > img.height:
            # 選択範囲が画像境界を超える場合のエラー
            raise ValueError("Selection area exceeds image boundaries")

        # 全体選択かどうかをログに記録
        if left == 0 and top == 0 and width == img.width and height == img.height:
            logger.info("Full image selection detected")

        decision_prompt = prompts.image_prompt(prompt, editing=True)

        logger.debug("Translating prompt")
        if ImageGenerator.is_gpt_image(generator_type):
            logger.info("GPT Image detected - skipping translation for editing")
            final_prompt = decision_prompt
        else:
            final_prompt = translate_image_prompt(decision_prompt, user_key=user_key)
        logger.debug(f"Final prompt for editing: {final_prompt}")

        # ImageGeneratorを使用して画像編集を実行（各ジェネレーターでマスク作成も実行）
        b64_img, usage = ImageGenerator.edit_image(
            generator_type,
            img,
            final_prompt,
            left,
            top,
            width,
            height,
            input_fidelity=input_fidelity,
        )
        if usage is not None and ImageGenerator.is_gpt_image(generator_type):
            from .usage_service import record_api_usage
            image_model = resolve_ai_runtime_settings(router.cfg).get("image_model")
            record_api_usage(user_key, image_model or DEFAULT_IMAGE_MODEL, usage)
        return b64_img

    except Exception as e:
        # エラーログを出力（本番環境では適切なロガーを使用）
        logger.error(f"Error in edit_image_core: {str(e)}", exc_info=True)
        raise


def translate_image_prompt(prompt, append_water_painting=False, user_key=None):
    completion = router.llm_chat(
        prompts.image_translation_messages(prompt, append_water_painting),
        temperature=0.0,
    )
    result = completion.choices[0].message.content
    from .usage_service import record_api_usage
    if user_key is not None:
        model_id = resolve_ai_runtime_settings(router.cfg)["llm_model"]
        record_api_usage(user_key, model_id, completion.usage)
    logger.debug(f"Translation result: {result}")
    return result

