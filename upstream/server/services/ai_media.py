from openai import OpenAI


class MediaClient:
    def __init__(self, cfg):
        if cfg.ai.media.provider != "openai":
            raise ValueError("Media provider must be 'openai'.")
        self.cfg = cfg
        self._openai = OpenAI(
            api_key=cfg.ai.media.openai.api_key or "dummy",
            base_url=cfg.ai.media.openai.base_url,
        )

    def generate_image(self, prompt, **kwargs):
        return self._openai.images.generate(
            model=self.cfg.ai.media.openai.image_model,
            prompt=prompt,
            timeout=self.cfg.ai.media.timeout_seconds,
            **kwargs,
        )

    def tts(
        self,
        text,
        voice="alloy",
        response_format="mp3",
        instructions=None,
        **kwargs,
    ):
        return self._openai.audio.speech.create(
            model=self.cfg.ai.media.openai.tts_model,
            input=text,
            voice=voice,
            response_format=response_format,
            instructions=instructions,
            timeout=self.cfg.ai.media.timeout_seconds,
            **kwargs,
        )

    def transcribe(self, file_path, **kwargs):
        with open(file_path, "rb") as f:
            return self._openai.audio.transcriptions.create(
                model=self.cfg.ai.media.openai.stt_model,
                file=f,
                timeout=self.cfg.ai.media.timeout_seconds,
                **kwargs,
            )

