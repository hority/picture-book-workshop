"""
PDF印刷処理のサービスモジュール
"""
import io
import logging
import os
from flask import send_file, session
from reportlab.lib.pagesizes import landscape, A4, portrait
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib import colors
from pathlib import Path

from server.models import PictureBook, Page, Image

# Configure logger for this module
logger = logging.getLogger(__name__)

# 禁則文字
prohibited_chars = ['、', '。', '」', '）']

def is_prohibited_char(char):
    """禁則文字かどうかを判定"""
    return char in prohibited_chars

def setup_font():
    """日本語フォントの登録"""
    font_path = os.getenv("PDF_FONT_PATH")
    if font_path:
        pdfmetrics.registerFont(TTFont("MPlus", font_path))
    else:
        pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))


def pdf_font_name():
    return "MPlus" if os.getenv("PDF_FONT_PATH") else "HeiseiKakuGo-W5"


def get_book_data(key):
    """絵本データの取得と前処理"""
    book = PictureBook.get(key)
    pages = Page.get_list(key)
    stories = [page['story'] for page in pages]
    image_urls = [page['image_url'] for page in pages]
    images = []
    for url in image_urls:
        if url:
            img = Image.get(url)
            images.append(img.data if img else None)
        else:
            images.append(None)
    return book, stories, images

def draw_page_border(canvas_obj, page_width, page_height, border_color):
    """ページの枠線を描画 (内部は同色25%塗り)"""
    if not border_color or border_color.lower() in ("none", "#ffffff", "white"):
        return
    try:
        color = colors.HexColor(border_color)
    except Exception:
        color = colors.black

    margin = 0
    canvas_obj.saveState()
    canvas_obj.setLineWidth(10)
    canvas_obj.setStrokeColor(color)
    fill = colors.Color(color.red, color.green, color.blue, alpha=0.25)
    canvas_obj.setFillColor(fill)
    canvas_obj.rect(
        margin,
        margin,
        page_width - 2 * margin,
        page_height - 2 * margin,
        stroke=1,
        fill=1,
    )
    canvas_obj.restoreState()

def draw_rounded_image(canvas_obj, image_buffer, x, y, width, height, radius=20, border_width=6):
    """角丸画像を白縁付きで描画"""
    img = ImageReader(image_buffer)
    path = canvas_obj.beginPath()
    path.roundRect(x, y, width, height, radius)
    canvas_obj.saveState()
    canvas_obj.clipPath(path, stroke=0, fill=0)
    canvas_obj.drawImage(img, x, y, width=width, height=height)
    canvas_obj.restoreState()
    canvas_obj.setLineWidth(border_width)
    canvas_obj.setStrokeColor(colors.white)
    canvas_obj.roundRect(x, y, width, height, radius, stroke=1, fill=0)

def split_title_to_lines(canvas_obj, title, max_width, font_name, font_size):
    """タイトルを指定幅で改行分割"""
    lines = []
    line = ""
    for char in title:
        line += char
        if canvas_obj.stringWidth(line + "あ", font_name, font_size) > max_width:
            lines.append(line[:-1])
            line = char
    if line:
        lines.append(line)
    return lines

def split_text_to_lines(canvas_obj, text, max_width, font_name, font_size):
    """テキストを指定幅で改行分割（分かち書き対応、長い単語の途中改行許可）"""

    # 1行に入るおおよその文字数を計算
    char_width = canvas_obj.stringWidth('あ', font_name, font_size)
    max_chars_per_line = max(int(max_width // char_width), 1)

    lines = []
    text = text.replace('。', '。 ').replace('、', '、 ')  # 句読点の後にスペースを挿入
    words = text.split()
    current_line = ''

    for word in words:
        test_line = f"{current_line} {word}" if current_line else word
        if canvas_obj.stringWidth(test_line, font_name, font_size) <= max_width:
            current_line = test_line
            continue

        if current_line:
            lines.append(current_line)
            current_line = ''

        if canvas_obj.stringWidth(word, font_name, font_size) <= max_width:
            current_line = word
        else:
            # 単語が長すぎる場合は途中で改行
            segments = [word[i:i + max_chars_per_line] for i in range(0, len(word), max_chars_per_line)]
            for seg in segments[:-1]:
                lines.append(seg)
            current_line = segments[-1]

    if current_line:
        lines.append(current_line)

    # スペースを削除（分かち書きを元に戻す）
    final_lines = [line.replace(' ', ' ') for line in lines]
    return final_lines

def apply_line_break_rules(lines):
    """禁則文字処理"""
    for l in range(len(lines)):
        if len(lines[l]) > 0 and is_prohibited_char(lines[l][0]):
            if l > 0:
                lines[l-1] += lines[l][0]
                lines[l] = lines[l][1:]
    # 空行を削除
    return [line for line in lines if line]

def draw_text_with_shadow(canvas_obj, text_lines, x, y_start, line_height=24):
    """シャドウ付きテキストの描画"""
    shadow_offsets = [
        (-1.5, -1.5), (0, -1.5), (1.5, -1.5),
        (-1.5, 0),              (1.5, 0),
        (-1.5, 1.5),  (0, 1.5),  (1.5, 1.5)
    ]
    
    # シャドウを描画
    for offset_x, offset_y in shadow_offsets:
        canvas_obj.setFillColor(colors.white)
        for line_index, line in enumerate(text_lines):
            y_position = y_start - line_index * line_height
            canvas_obj.drawString(x + offset_x, y_position + offset_y, line)
    
    # 本文を描画
    canvas_obj.setFillColor(colors.black)
    for line_index, line in enumerate(text_lines):
        y_position = y_start - line_index * line_height
        canvas_obj.drawString(x, y_position, line)

def draw_cover_page(canvas_obj, book, images, page_width, page_height, margin_top, margin_left, image_size, border_color=None):
    """表紙ページの描画"""
    draw_page_border(canvas_obj, page_width, page_height, border_color)
    title = book['title']

    max_width = page_width - margin_left * 2
    font_size = 48
    min_font_size = 24

    while canvas_obj.stringWidth(title, pdf_font_name(), font_size) > max_width and font_size > min_font_size:
        font_size -= 2

    if canvas_obj.stringWidth(title, pdf_font_name(), font_size) <= max_width:
        title_lines = [title]
    else:
        title_lines = split_title_to_lines(canvas_obj, title, max_width, pdf_font_name(), font_size)

    line_height = font_size * 1.25
    y_offset = 0
    for line in title_lines:
        canvas_obj.setFont(pdf_font_name(), font_size)
        canvas_obj.setFillColor(colors.black)
        line_width = canvas_obj.stringWidth(line, pdf_font_name(), font_size)
        x = (page_width - line_width) / 2
        canvas_obj.drawString(x, page_height - margin_top - y_offset - font_size, line)
        y_offset += line_height
    
    # 表紙画像の描画
    if len(images) > 0 and images[0] is not None:
        image_buffer = io.BytesIO(images[0])
        image_x, image_y = margin_left, page_height - margin_top - y_offset - image_size - 48
        draw_rounded_image(canvas_obj, image_buffer, image_x, image_y, image_size, image_size)
    
    # 作者情報の描画
    author = book['user']['name']
    canvas_obj.setFont(pdf_font_name(), 24)
    canvas_obj.setFillColor(colors.black)
    lang = session.get('language', 'ja')
    author_label = "さく：" if lang == 'ja' else "by:"
    art_label = "え　：" if lang == 'ja' else "art:"
    author_text1 = author_label + author
    author_text2 = art_label + author
    width1 = canvas_obj.stringWidth(author_text1, pdf_font_name(), 24)
    width2 = canvas_obj.stringWidth(author_text2, pdf_font_name(), 24)
    x = page_width - margin_left
    canvas_obj.drawString(x - width1, margin_top + 48, author_text1)
    canvas_obj.drawString(x - width2, margin_top + 48 - 30, author_text2)

def draw_story_page_portrait(canvas_obj, story, image_buffer, page_width, page_height, margin_top, margin_left, image_size, text_width, page_number, border_color=None):
    """縦向きストーリーページの描画"""
    draw_page_border(canvas_obj, page_width, page_height, border_color)
    # 画像の描画
    image_x, image_y = margin_left, page_height - margin_top - image_size
    text_x, text_y = margin_left, image_y - 24  # text_margin = 24
    
    if image_buffer is not None:
        draw_rounded_image(canvas_obj, image_buffer, image_x, image_y, image_size, image_size)
    
    # テキストの描画
    canvas_obj.setFont(pdf_font_name(), 20)
    canvas_obj.setFillColor(colors.black)
    
    text_lines = split_text_to_lines(canvas_obj, story, text_width, pdf_font_name(), 20)
    text_lines = apply_line_break_rules(text_lines)
    
    # テキスト位置の調整
    total_height = len(text_lines) * 24
    available_height = text_y - margin_top
    y_start = text_y
    
    if total_height > available_height:
        y_start = margin_top + total_height
    
    draw_text_with_shadow(canvas_obj, text_lines, text_x, y_start)
    
    # ページ番号の描画
    draw_page_number_portrait(canvas_obj, page_number, page_width, margin_top)

def draw_cover_page_landscape(canvas_obj, book, images, page_width, page_height, margin_top, margin_left, image_width, image_height, border_color=None):
    """横向き表紙ページの描画"""
    draw_page_border(canvas_obj, page_width, page_height, border_color)
    title = book['title']

    # 右半分の開始位置
    right_start_x = margin_left * 2 + image_width

    # 表紙画像を右寄せで配置
    if len(images) > 0 and images[0] is not None:
        image_buffer = io.BytesIO(images[0])
        image_x = right_start_x + image_width - image_height
        image_y = margin_top + 80
        draw_rounded_image(canvas_obj, image_buffer, image_x, image_y, image_height, image_height)

    # タイトルを中央寄せで配置
    max_width = image_width
    font_size = 36
    min_font_size = 20

    while canvas_obj.stringWidth(title, pdf_font_name(), font_size) > max_width and font_size > min_font_size:
        font_size -= 1

    if canvas_obj.stringWidth(title, pdf_font_name(), font_size) <= max_width:
        title_lines = [title]
    else:
        title_lines = split_title_to_lines(canvas_obj, title, max_width, pdf_font_name(), font_size)

    title_start_y = page_height - margin_top - 30
    line_height = font_size * 1.25
    for i, line in enumerate(title_lines):
        canvas_obj.setFont(pdf_font_name(), font_size)
        canvas_obj.setFillColor(colors.black)
        line_width = canvas_obj.stringWidth(line, pdf_font_name(), font_size)
        title_x = right_start_x + (image_width - line_width) / 2
        canvas_obj.drawString(title_x, title_start_y - i * line_height, line)

    # 作者情報を右寄せで配置
    author = book['user']['name']
    canvas_obj.setFont(pdf_font_name(), 24)
    canvas_obj.setFillColor(colors.black)
    lang = session.get('language', 'ja')
    author_label = "さく：" if lang == 'ja' else "by:"
    art_label = "え　：" if lang == 'ja' else "art:"
    author_text1 = author_label + author
    author_text2 = art_label + author

    author_width1 = canvas_obj.stringWidth(author_text1, pdf_font_name(), 24)
    author_width2 = canvas_obj.stringWidth(author_text2, pdf_font_name(), 24)

    author_x1 = right_start_x + image_width - author_width1
    author_x2 = right_start_x + image_width - author_width2
    author_y = margin_top + 20

    canvas_obj.drawString(author_x1, author_y, author_text1)
    canvas_obj.drawString(author_x2, author_y - 30, author_text2)

def draw_story_page_landscape(canvas_obj, story, image_buffer, page_width, page_height, margin_left, margin_top, image_width, image_height, text_area_x, text_area_width, page_number, border_color=None):
    """横向きストーリーページの描画"""
    draw_page_border(canvas_obj, page_width, page_height, border_color)
    # 画像を左半分に配置
    if image_buffer is not None:
        image_x = margin_left + (image_width - image_height) / 2
        image_y = (page_height - image_height) / 2
        draw_rounded_image(canvas_obj, image_buffer, image_x, image_y, image_height, image_height)
    
    # テキストを右半分に配置
    canvas_obj.setFont(pdf_font_name(), 20)
    canvas_obj.setFillColor(colors.black)
    
    text_lines = split_text_to_lines(canvas_obj, story, text_area_width, pdf_font_name(), 20)
    text_lines = apply_line_break_rules(text_lines)
    
    # テキストを右半分の中央に配置
    total_height = len(text_lines) * 24
    y_start = (page_height + total_height) / 2
    
    draw_text_with_shadow(canvas_obj, text_lines, text_area_x, y_start)
    
    # ページ番号の描画（左右両方）
    draw_page_numbers_landscape(canvas_obj, page_number, margin_left, margin_top, image_width, text_area_x, text_area_width)

def draw_page_number_portrait(canvas_obj, page_number, page_width, margin_top):
    """縦向きページ番号の描画"""
    page_text = f"- {page_number} -"
    canvas_obj.setFont(pdf_font_name(), 16)
    page_text_width = canvas_obj.stringWidth(page_text, pdf_font_name(), 16)
    page_x = (page_width - page_text_width) / 2
    canvas_obj.drawString(page_x, margin_top / 2, page_text)

def draw_page_numbers_landscape(canvas_obj, page_number, margin_left, margin_top, image_width, text_area_x, text_area_width):
    """横向きページ番号の描画（左右両方）"""
    canvas_obj.setFont(pdf_font_name(), 16)
    
    # 左半分のページ番号（ページ番号 x 2 - 1）
    left_page_number = page_number * 2 - 1
    left_page_text = f"- {left_page_number} -"
    left_page_width = canvas_obj.stringWidth(left_page_text, pdf_font_name(), 16)
    left_page_x = margin_left + (image_width - left_page_width) / 2
    canvas_obj.drawString(left_page_x, margin_top / 2, left_page_text)
    
    # 右半分のページ番号（ページ番号 x 2）
    right_page_number = page_number * 2
    right_page_text = f"- {right_page_number} -"
    right_page_width = canvas_obj.stringWidth(right_page_text, pdf_font_name(), 16)
    right_page_x = text_area_x + (text_area_width - right_page_width) / 2
    canvas_obj.drawString(right_page_x, margin_top / 2, right_page_text)

def export_pdf_portrait(key, border_color=None):
    """縦向きPDF出力"""
    setup_font()
    book, stories, images = get_book_data(key)
    
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=portrait(A4))
    
    page_width, page_height = portrait(A4)
    margin_top = page_height * 0.07
    margin_left = page_width * 0.07
    image_size = page_width - margin_left * 2
    text_width = page_width - margin_left * 2
    
    # 表紙を作成
    draw_cover_page(c, book, images, page_width, page_height, margin_top, margin_left, image_size, border_color)
    c.showPage()
    
    # ストーリーページを作成
    for i in range(1, len(stories)):
        image_buffer = None
        if len(images) > i and images[i] is not None:
            image_buffer = io.BytesIO(images[i])

        draw_story_page_portrait(c, stories[i], image_buffer, page_width, page_height, margin_top, margin_left, image_size, text_width, i, border_color)
        c.showPage()
    
    # PDFの設定と出力
    title = book['title']
    author = book['user']['name']
    c.setTitle(f"{title} - {author}")
    c.save()
    
    buffer.seek(0)
    return send_file(
        buffer,
        download_name=f"{title}.pdf",
        mimetype="application/pdf",
        as_attachment=True
    )

def export_pdf_landscape(key, border_color=None):
    """横向きPDF出力"""
    setup_font()
    book, stories, images = get_book_data(key)
    
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=landscape(A4))
    
    page_width, page_height = landscape(A4)
    margin_top = page_height * 0.07
    margin_left = page_width * 0.07
    
    # 横向きレイアウト: 左半分に画像、右半分にテキスト
    image_width = (page_width - margin_left * 3) / 2
    image_height = page_height - margin_top * 2 - 160
    text_area_x = margin_left * 2 + image_width
    text_area_width = image_width
    
    # 表紙を作成
    draw_cover_page_landscape(c, book, images, page_width, page_height, margin_top, margin_left, image_width, image_height, border_color)
    c.showPage()
    
    # ストーリーページを作成
    for i in range(1, len(stories)):
        image_buffer = None
        if len(images) > i and images[i] is not None:
            image_buffer = io.BytesIO(images[i])

        draw_story_page_landscape(c, stories[i], image_buffer, page_width, page_height, margin_left, margin_top, image_width, image_height, text_area_x, text_area_width, i, border_color)
        c.showPage()
    
    # PDFの設定と出力
    title = book['title']
    author = book['user']['name']
    c.setTitle(f"{title} - {author} (横向き)")
    c.save()
    
    buffer.seek(0)
    return send_file(
        buffer,
        download_name=f"{title}-横.pdf",
        mimetype="application/pdf",
        as_attachment=True
    )
