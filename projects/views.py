from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from projects.decorators import ajax_login_required
from projects.forms import ProjectForm
from projects.models import Project

PROJECTS_PER_PAGE = 12


def _projects_queryset():
    return Project.objects.select_related("owner").prefetch_related("participants")


# JS-запросы (избранное, участие, завершение) берут CSRF-токен из cookie, поэтому на
# страницах с кнопками гарантируем, что cookie выдана, даже если на странице нет форм.
@ensure_csrf_cookie
def project_list(request):
    projects = _projects_queryset().order_by("-created_at", "-id")
    page_obj = Paginator(projects, PROJECTS_PER_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "projects/project_list.html",
        {"projects": projects, "page_obj": page_obj, "query_prefix": ""},
    )


@ensure_csrf_cookie
def project_detail(request, project_id):
    project = get_object_or_404(_projects_queryset(), pk=project_id)
    return render(request, "projects/project-details.html", {"project": project})


@login_required
@ensure_csrf_cookie
def favorite_projects(request):
    projects = (
        _projects_queryset()
        .filter(interested_users=request.user)
        .order_by("-created_at", "-id")
    )
    return render(request, "projects/favorite_projects.html", {"projects": projects})


@login_required
def create_project(request):
    form = ProjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.owner = request.user
        project.save()
        project.participants.add(request.user)
        return redirect("projects:detail", project_id=project.pk)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": False})


@login_required
def edit_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.pk:
        raise PermissionDenied("Редактировать проект может только его автор.")
    form = ProjectForm(request.POST or None, instance=project)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("projects:detail", project_id=project.pk)
    return render(request, "projects/create-project.html", {"form": form, "is_edit": True})


@require_POST
@ajax_login_required
def complete_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id != request.user.pk:
        return JsonResponse(
            {"status": "error", "message": "Завершить проект может только его автор."}, status=403
        )
    if project.status != Project.STATUS_OPEN:
        return JsonResponse({"status": "error", "message": "Проект уже завершён."}, status=400)
    project.status = Project.STATUS_CLOSED
    project.save(update_fields=["status"])
    return JsonResponse({"status": "ok", "project_status": project.status})


@require_POST
@ajax_login_required
def toggle_participate(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if project.owner_id == request.user.pk:
        return JsonResponse(
            {"status": "error", "message": "Автор всегда участвует в своём проекте."}, status=403
        )
    if project.participants.filter(pk=request.user.pk).exists():
        project.participants.remove(request.user)
        participant = False
    else:
        project.participants.add(request.user)
        participant = True
    return JsonResponse({"status": "ok", "participant": participant})


@require_POST
@ajax_login_required
def toggle_favorite(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    if request.user.favorites.filter(pk=project.pk).exists():
        request.user.favorites.remove(project)
        favorited = False
    else:
        request.user.favorites.add(project)
        favorited = True
    return JsonResponse({"status": "ok", "favorited": favorited})
