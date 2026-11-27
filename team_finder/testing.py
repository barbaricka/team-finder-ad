"""Общие вспомогательные средства для тестов."""
import shutil
import tempfile

from django.test import TestCase, override_settings

from users.models import User


class MediaIsolatedTestCase(TestCase):
    """TestCase, который пишет загруженные файлы (аватарки) во временную папку."""

    @classmethod
    def setUpClass(cls):
        cls._media_dir = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_dir)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_dir, ignore_errors=True)


def create_user(email, name="Тест", surname="Тестов", password="pass12345", **extra):
    return User.objects.create_user(
        email=email, password=password, name=name, surname=surname, **extra
    )
