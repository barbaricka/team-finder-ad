from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from users.forms import ChangePasswordForm, LoginForm, ProfileEditForm, RegisterForm
from users.models import User

USERS_PER_PAGE = 12

# Допустимые значения GET-параметра filter на странице пользователей.
FILTER_OWNERS_OF_FAVORITES = "owners-of-favorite-projects"
FILTER_OWNERS_OF_PARTICIPATING = "owners-of-participating-projects"
FILTER_INTERESTED_IN_MY = "interested-in-my-projects"
FILTER_PARTICIPANTS_OF_MY = "participants-of-my-projects"


def register_view(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("users:login")
    return render(request, "users/register.html", {"form": form})


def login_view(request):
    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        next_url = request.GET.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect("/projects/list/")
    return render(request, "users/login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("/projects/list/")


def user_detail(request, user_id):
    profile_user = get_object_or_404(User, pk=user_id)
    return render(request, "users/user-details.html", {"user": profile_user})


@login_required
def edit_profile(request):
    form = ProfileEditForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("users:detail", user_id=request.user.pk)
    return render(request, "users/edit_profile.html", {"form": form})


@login_required
def change_password(request):
    form = ChangePasswordForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        return redirect("users:detail", user_id=user.pk)
    return render(request, "users/change_password.html", {"form": form})


def filter_users(users, filter_name, current_user):
    """Фильтрация пользователей по одному из четырёх критериев (вариант 1).

    Из выборок для критериев 2-4 исключается сам пользователь: автор проекта
    автоматически становится его участником, и иначе он всегда видел бы самого себя.
    """
    if filter_name == FILTER_OWNERS_OF_FAVORITES:
        users = users.filter(owned_projects__interested_users=current_user)
    elif filter_name == FILTER_OWNERS_OF_PARTICIPATING:
        users = users.filter(owned_projects__participants=current_user).exclude(pk=current_user.pk)
    elif filter_name == FILTER_INTERESTED_IN_MY:
        users = users.filter(favorites__owner=current_user).exclude(pk=current_user.pk)
    elif filter_name == FILTER_PARTICIPANTS_OF_MY:
        users = users.filter(participated_projects__owner=current_user).exclude(pk=current_user.pk)
    else:
        return users, ""
    return users.distinct(), filter_name


def user_list(request):
    users = User.objects.order_by("id")
    active_filter = ""
    if request.user.is_authenticated and request.GET.get("filter"):
        users, active_filter = filter_users(users, request.GET["filter"], request.user)

    page_obj = Paginator(users, USERS_PER_PAGE).get_page(request.GET.get("page"))
    context = {
        "participants": users,
        "page_obj": page_obj,
        "active_filter": active_filter,
        "query_prefix": f"filter={active_filter}&" if active_filter else "",
    }
    return render(request, "users/participants.html", context)
