from functools import wraps

from django.http import JsonResponse


def ajax_login_required(view):
    """Для JSON-эндпоинтов: вместо редиректа на страницу входа отвечаем 401 в формате JSON."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"status": "error", "message": "Войдите или зарегистрируйтесь."}, status=401
            )
        return view(request, *args, **kwargs)

    return wrapper
