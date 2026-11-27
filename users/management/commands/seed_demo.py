"""Создаёт демо-данные: несколько пользователей и проекты у каждого из них.

Запуск: python manage.py seed_demo
Команда идемпотентна: повторный запуск не создаёт дубликатов.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from projects.models import Project
from users.models import User

DEMO_PASSWORD = "password"

DEMO_USERS = [
    {"email": "maria@example.com", "name": "Мария", "surname": "Иванова", "phone": "+79990000001",
     "about": "Backend-разработчица, люблю Django и аккуратные API.",
     "github_url": "https://github.com/maria-demo"},
    {"email": "ivan@example.com", "name": "Иван", "surname": "Петров", "phone": "+79990000002",
     "about": "Fullstack-разработчик. Ищу команду для pet-проектов.", "github_url": ""},
    {"email": "anna@example.com", "name": "Анна", "surname": "Смирнова", "phone": "+79990000003",
     "about": "UX/UI-дизайнер. Рисую интерфейсы, которыми приятно пользоваться.", "github_url": ""},
    {"email": "dmitry@example.com", "name": "Дмитрий", "surname": "Соколов", "phone": "",
     "about": "DevOps: Docker, CI/CD, мониторинг.", "github_url": "https://github.com/dmitry-demo"},
    {"email": "elena@example.com", "name": "Елена", "surname": "Кузнецова", "phone": "",
     "about": "Data scientist, интересуюсь рекомендательными системами.", "github_url": ""},
]

# (email автора, название, описание, статус, ссылка на GitHub)
DEMO_PROJECTS = [
    ("maria@example.com", "Трекер привычек", "Веб-приложение для отслеживания привычек.", "open", "https://github.com/maria-demo/habits"),
    ("maria@example.com", "Telegram-бот погоды", "Бот присылает прогноз по расписанию.", "open", ""),
    ("maria@example.com", "Агрегатор рецептов", "Поиск рецептов по ингредиентам из холодильника.", "closed", ""),
    ("ivan@example.com", "Платформа для pet-проектов", "Сайт для поиска единомышленников.", "open", ""),
    ("ivan@example.com", "Мини-CRM для фрилансеров", "Клиенты, задачи и счета в одном месте.", "open", ""),
    ("ivan@example.com", "Блог на Django", "Блог с комментариями и тегами.", "closed", ""),
    ("anna@example.com", "Дизайн-система для стартапов", "Набор компонентов в Figma и код на React.", "open", ""),
    ("anna@example.com", "Лендинг для курса по UX", "Нужен разработчик для вёрстки.", "open", ""),
    ("anna@example.com", "Мобильное приложение для медитаций", "Прототип и тестирование гипотез.", "open", ""),
    ("dmitry@example.com", "Шаблон CI/CD", "Готовый пайплайн GitHub Actions для Django-проектов.", "open", "https://github.com/dmitry-demo/ci"),
    ("dmitry@example.com", "Мониторинг домашней лаборатории", "Grafana и Prometheus для домашних сервисов.", "open", ""),
    ("dmitry@example.com", "Telegram-бот для алертов", "Уведомления об упавших сервисах.", "closed", ""),
    ("elena@example.com", "Рекомендации фильмов", "Модель рекомендаций на открытых данных.", "open", ""),
    ("elena@example.com", "Анализ тональности отзывов", "Классификатор отзывов на русском языке.", "open", ""),
    ("elena@example.com", "Дашборд личных финансов", "Визуализация расходов из банковских выписок.", "open", ""),
]

# Участие и избранное: (email пользователя, название проекта)
DEMO_PARTICIPATION = [
    ("ivan@example.com", "Трекер привычек"),
    ("anna@example.com", "Трекер привычек"),
    ("maria@example.com", "Платформа для pet-проектов"),
    ("dmitry@example.com", "Платформа для pet-проектов"),
    ("elena@example.com", "Дизайн-система для стартапов"),
    ("maria@example.com", "Шаблон CI/CD"),
]
DEMO_FAVORITES = [
    ("maria@example.com", "Платформа для pet-проектов"),
    ("maria@example.com", "Дизайн-система для стартапов"),
    ("ivan@example.com", "Трекер привычек"),
    ("anna@example.com", "Рекомендации фильмов"),
]


class Command(BaseCommand):
    help = "Создаёт демо-пользователей и демо-проекты (пароль у всех: password)."

    @transaction.atomic
    def handle(self, *args, **options):
        users = {}
        for data in DEMO_USERS:
            data = dict(data)
            email = data.pop("email")
            user, created = User.objects.get_or_create(email=email, defaults=data)
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[email] = user

        projects = {}
        for email, name, description, status, github_url in DEMO_PROJECTS:
            project, created = Project.objects.get_or_create(
                owner=users[email],
                name=name,
                defaults={"description": description, "status": status, "github_url": github_url},
            )
            project.participants.add(users[email])
            projects[name] = project

        for email, name in DEMO_PARTICIPATION:
            projects[name].participants.add(users[email])
        for email, name in DEMO_FAVORITES:
            users[email].favorites.add(projects[name])

        self.stdout.write(self.style.SUCCESS(
            f"Готово: пользователей — {User.objects.count()}, проектов — {Project.objects.count()}. "
            f"Пароль демо-пользователей: {DEMO_PASSWORD}"
        ))
