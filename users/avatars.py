"""Генерация аватарки по умолчанию: первая буква имени на однотонном фоне."""
import io
import random
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

AVATAR_SIZE = 256
FONT_PATH = settings.BASE_DIR / "static" / "fonts" / "Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"

# Спокойные пастельные фоны и тёмная буква: буква хорошо видна, фон не режет глаз.
BACKGROUNDS = [
    (253, 255, 182),
    (202, 255, 191),
    (155, 246, 255),
    (189, 224, 254),
    (255, 214, 165),
    (255, 198, 255),
    (255, 173, 173),
    (205, 193, 255),
]
LETTER_COLOR = (45, 48, 60)


def _load_font(size):
    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except OSError:
        return ImageFont.load_default(size)


def generate_avatar(name):
    """Возвращает (имя_файла, ContentFile) с PNG-аватаркой для переданного имени."""
    letter = (name or "?").strip()[:1].upper() or "?"
    image = Image.new("RGB", (AVATAR_SIZE, AVATAR_SIZE), random.choice(BACKGROUNDS))
    draw = ImageDraw.Draw(image)
    font = _load_font(int(AVATAR_SIZE * 0.55))
    left, top, right, bottom = draw.textbbox((0, 0), letter, font=font)
    x = (AVATAR_SIZE - (right - left)) / 2 - left
    y = (AVATAR_SIZE - (bottom - top)) / 2 - top
    draw.text((x, y), letter, font=font, fill=LETTER_COLOR)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return f"avatar_{uuid.uuid4()}.png", ContentFile(buffer.getvalue())
