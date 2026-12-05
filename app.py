import base64
import binascii
import io
import os
from pathlib import Path
from types import SimpleNamespace as NS

from flask import Flask, abort, render_template, request
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError
from upstream.server import print_service
from upstream.server.services import story_service, picturebook_prompts

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 12 * 1024 * 1024

@app.after_request
def protect(response):
    response.headers['Content-Security-Policy'] = ("default-src 'none'; script-src 'self'; "
        "style-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'none'; "
        "base-uri 'none'; frame-ancestors 'none'")
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response

def payload():
    result = request.get_json(silent=True)
    if not isinstance(result, dict):
        abort(400)
    return result

def plain(value, limit):
    if not isinstance(value, str):
        abort(400)
    return value.strip()[:limit]

@app.get('/')
def index():
    static = Path(app.static_folder)
    has_react = all((static / name).is_file() for name in ('react-editor.js', 'react-editor.css'))
    return render_template('index.html', live=bool(os.getenv('OPENAI_API_KEY')), has_react=has_react)

@app.post('/api/story')
def draft():
    data = payload()
    title = plain(data.get('title'), 60) or 'もりの おとしもの'
    hero = plain(data.get('hero'), 60) or 'うさぎ'
    idea = plain(data.get('idea'), 240)
    try:
        result = story_service.generate_story_and_prompt(title, hero, idea, None)
    except Exception:
        return {'error': '下書きをつくれませんでした。設定と入力を確認してください。'}, 502
    return {'title': title, 'pages': [result[f'story{i}'][:180] for i in range(1, 5)]}

def local_picture(page):
    canvas = Image.new('RGB', (512, 512), ('#f7e8d2','#dfeedd','#e9e2f1','#d9edf2','#f6e3da')[page])
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((335, 47, 427, 137), fill='#e2a14b')
    draw.polygon(((0,399),(133,184),(278,432),(368,241),(512,376),(512,512),(0,512)), fill='#548773')
    draw.ellipse((159,320,353,499),fill='#fff7e2',outline='#4b3e36',width=3)
    draw.ellipse((191,247,235,378),fill='#fff7e2',outline='#4b3e36',width=3)
    draw.ellipse((275,250,319,378),fill='#fff7e2',outline='#4b3e36',width=3)
    draw.ellipse((163,318,350,468),fill='#fff7e2')
    for x in [227, 280]:
        draw.ellipse((x,380,x+12,394), fill='#4b3e36')
    draw.arc((243,388,271,415),0,180,fill='#4b3e36',width=3)
    output = io.BytesIO()
    canvas.save(output, 'PNG')
    return output.getvalue()

def normalise(raw):
    if len(raw) > 8 * 1024 * 1024:
        abort(400)
    try:
        with Image.open(io.BytesIO(raw), formats=['PNG', 'JPEG', 'WEBP']) as picture:
            if picture.width * picture.height > 4_194_304:
                abort(400)
            picture = ImageOps.contain(picture.convert('RGB'), (512, 512))
            output = io.BytesIO()
            picture.save(output, 'PNG')
            return output.getvalue()
    except (UnidentifiedImageError, ValueError, OSError, Image.DecompressionBombError):
        abort(400)

@app.post('/api/illustration')
def illustration():
    data = payload()
    page = data.get('page')
    if type(page) is not int or not 0 <= page <= 4:
        abort(400)
    text = plain(data.get('text'), 180)
    key = os.getenv('OPENAI_API_KEY')
    if key:
        from upstream.server.services.ai_media import MediaClient
        settings = NS(ai=NS(media=NS(provider='openai',timeout_seconds=150,openai=NS(
            api_key=key,base_url=None,image_model=os.getenv('PICTUREBOOK_IMAGE_MODEL','gpt-image-1')))))
        try:
            prompt = picturebook_prompts.image_prompt(text or 'うさぎの えほんの ひょうし')
            result = MediaClient(settings).generate_image(prompt, size='1024x1024')
            raw = normalise(base64.b64decode(result.data[0].b64_json,validate=True))
        except Exception:
            return {'error':'絵をつくれませんでした。設定と入力を確認してください。'}, 502
    else:
        raw = local_picture(page)
    return {'png': base64.b64encode(raw).decode('ascii')}

@app.post('/api/pdf')
def pdf():
    data = payload()
    title = plain(data.get('title'), 60) or 'えほん'
    pages = data.get('pages')
    images = data.get('images')
    if not isinstance(pages, list) or len(pages) != 4 or not isinstance(images, list) or len(images) != 5:
        abort(400)
    story_pages = [''] + [plain(page, 180) for page in pages]
    decoded = []
    for image in images:
        if image is None:
            decoded.append(None)
            continue
        if not isinstance(image, str) or len(image) > 11_200_000:
            abort(400)
        try:
            decoded.append(normalise(base64.b64decode(image,validate=True)))
        except (ValueError, binascii.Error):
            abort(400)
    book = {'title': title, 'user': {'name': 'えほんこうぼう'}}
    if data.get('orientation') == 'landscape':
        return print_service.export_pdf_landscape(book, story_pages, decoded)
    return print_service.export_pdf_portrait(book, story_pages, decoded)
