import re
from urllib.parse import urlparse

from django.core.exceptions import ValidationError

PHONE_PATTERN = re.compile(r"^(?:8|\+7)\d{10}$")
GITHUB_HOSTS = {"github.com", "www.github.com"}


def normalize_phone(value):
    """Проверяет формат 8XXXXXXXXXX / +7XXXXXXXXXX и приводит номер к виду +7XXXXXXXXXX."""
    value = (value or "").strip()
    if not value:
        return ""
    if not PHONE_PATTERN.match(value):
        raise ValidationError("Введите номер телефона в формате 8XXXXXXXXXX или +7XXXXXXXXXX.")
    if value.startswith("8"):
        value = "+7" + value[1:]
    return value


def validate_github_url(value):
    """Ссылка должна быть корректной и вести именно на GitHub."""
    if not value:
        return
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in GITHUB_HOSTS:
        raise ValidationError(
            "Ссылка должна вести на GitHub, например https://github.com/username."
        )
