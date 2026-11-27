from django.test import Client
from django.urls import reverse

from projects.models import Project
from team_finder.testing import MediaIsolatedTestCase, create_user


class BaseProjectTestCase(MediaIsolatedTestCase):
    def setUp(self):
        self.owner = create_user("owner@example.com", name="Олег", surname="Автор")
        self.other = create_user("other@example.com", name="Ольга", surname="Гость")
        self.project = Project.objects.create(
            name="Тестовый проект", description="Описание", owner=self.owner
        )
        self.project.participants.add(self.owner)


class ProjectListTests(BaseProjectTestCase):
    def test_root_redirects_to_project_list(self):
        response = self.client.get("/")
        self.assertRedirects(response, "/projects/list/", fetch_redirect_response=False)

    def test_list_is_public_and_newest_first(self):
        newest = Project.objects.create(name="Самый новый", owner=self.other)
        response = self.client.get(reverse("projects:list"))
        self.assertEqual(response.status_code, 200)
        names = [project.name for project in response.context["page_obj"]]
        self.assertEqual(names, [newest.name, self.project.name])
        self.assertContains(response, "Самый новый")

    def test_pagination_12_per_page(self):
        for i in range(14):
            Project.objects.create(name=f"Проект {i}", owner=self.owner)
        self.assertEqual(len(self.client.get("/projects/list/").context["page_obj"]), 12)
        self.assertEqual(len(self.client.get("/projects/list/?page=2").context["page_obj"]), 3)

    def test_heart_icon_only_for_authenticated(self):
        marker = 'data-project-id="'  # атрибут есть только у самой кнопки-сердечка
        self.assertNotContains(self.client.get("/projects/list/"), marker)
        self.client.force_login(self.other)
        self.assertContains(self.client.get("/projects/list/"), marker)


class ProjectDetailTests(BaseProjectTestCase):
    def test_detail_page(self):
        response = self.client.get(reverse("projects:detail", args=[self.project.pk]))
        self.assertContains(response, "Тестовый проект")
        self.assertEqual(self.client.get("/projects/999999/").status_code, 404)

    def test_owner_sees_controls_and_guest_sees_participate(self):
        url = reverse("projects:detail", args=[self.project.pk])
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(url), "complete-project-btn")
        self.client.force_login(self.other)
        response = self.client.get(url)
        self.assertContains(response, "participate-btn")
        self.assertNotContains(response, "complete-project-btn")


class ProjectCreateEditTests(BaseProjectTestCase):
    def test_create_requires_login(self):
        response = self.client.get(reverse("projects:create"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/users/login/"))

    def test_create_project(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("projects:create")).status_code, 200)
        response = self.client.post(reverse("projects:create"), {
            "name": "Новый", "description": "Текст", "github_url": "", "status": "open",
        })
        project = Project.objects.get(name="Новый")
        self.assertRedirects(response, f"/projects/{project.pk}/", fetch_redirect_response=False)
        self.assertEqual(project.owner, self.other)
        self.assertIn(self.other, project.participants.all())

    def test_create_validation(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("projects:create"), {
            "name": "", "description": "", "github_url": "https://gitlab.com/x", "status": "open",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Project.objects.filter(owner=self.other).exists())

    def test_status_is_restricted_to_two_values(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("projects:create"), {
            "name": "X", "description": "", "github_url": "", "status": "archived",
        })
        self.assertEqual(response.status_code, 200)

    def test_edit_only_by_owner(self):
        url = reverse("projects:edit", args=[self.project.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 403)
        hack = {"name": "Взлом", "status": "open"}
        self.assertEqual(self.client.post(url, hack).status_code, 403)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Тестовый проект")

    def test_owner_can_edit(self):
        url = reverse("projects:edit", args=[self.project.pk])
        self.client.force_login(self.owner)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_edit"])
        self.assertEqual(response.context["form"].initial["name"], "Тестовый проект")
        response = self.client.post(url, {
            "name": "Переименован", "description": "", "github_url": "", "status": "closed",
        })
        self.assertRedirects(
            response, f"/projects/{self.project.pk}/", fetch_redirect_response=False
        )
        self.project.refresh_from_db()
        self.assertEqual((self.project.name, self.project.status), ("Переименован", "closed"))


class ProjectActionsTests(BaseProjectTestCase):
    def _post(self, name, user=None):
        if user:
            self.client.force_login(user)
        return self.client.post(reverse(f"projects:{name}", args=[self.project.pk]))

    def test_complete_by_owner(self):
        response = self._post("complete", self.owner)
        self.assertEqual(response.json(), {"status": "ok", "project_status": "closed"})
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, "closed")
        self.assertEqual(self._post("complete").status_code, 400)  # уже закрыт

    def test_complete_requires_auth_and_ownership(self):
        self.assertEqual(self._post("complete").status_code, 401)
        self.assertEqual(self._post("complete", self.other).status_code, 403)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, "open")

    def test_toggle_participate(self):
        self.assertEqual(self._post("toggle-participate").status_code, 401)
        response = self._post("toggle-participate", self.other)
        self.assertEqual(response.json(), {"status": "ok", "participant": True})
        self.assertIn(self.other, self.project.participants.all())
        response = self._post("toggle-participate")
        self.assertEqual(response.json(), {"status": "ok", "participant": False})
        self.assertNotIn(self.other, self.project.participants.all())

    def test_owner_cannot_leave_own_project(self):
        self.assertEqual(self._post("toggle-participate", self.owner).status_code, 403)
        self.assertIn(self.owner, self.project.participants.all())

    def test_toggle_favorite(self):
        self.assertEqual(self._post("toggle-favorite").status_code, 401)
        response = self._post("toggle-favorite", self.other)
        self.assertEqual(response.json(), {"status": "ok", "favorited": True})
        self.assertIn(self.project, self.other.favorites.all())
        response = self._post("toggle-favorite")
        self.assertEqual(response.json(), {"status": "ok", "favorited": False})
        self.assertNotIn(self.project, self.other.favorites.all())

    def test_actions_accept_only_post(self):
        self.client.force_login(self.other)
        for name in ("complete", "toggle-participate", "toggle-favorite"):
            url = reverse(f"projects:{name}", args=[self.project.pk])
            self.assertEqual(self.client.get(url).status_code, 405, name)

    def test_actions_on_missing_project_return_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post("/projects/999999/toggle-favorite/").status_code, 404)


class CsrfTests(BaseProjectTestCase):
    def test_pages_with_buttons_set_csrf_cookie(self):
        self.client.force_login(self.other)
        for url in ("/projects/list/", f"/projects/{self.project.pk}/"):
            self.assertIn("csrftoken", self.client.get(url).cookies, url)
        self.assertIn("csrftoken", self.client.get("/projects/favorites/").cookies)

    def test_ajax_request_works_with_token_and_fails_without(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.other)
        token = client.get("/projects/list/").cookies["csrftoken"].value
        url = reverse("projects:toggle-favorite", args=[self.project.pk])
        self.assertEqual(client.post(url).status_code, 403)
        self.assertEqual(client.post(url, HTTP_X_CSRFTOKEN=token).status_code, 200)


class FavoritesPageTests(BaseProjectTestCase):
    def test_requires_login(self):
        response = self.client.get(reverse("projects:favorites"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/users/login/"))

    def test_shows_only_own_favorites(self):
        second = Project.objects.create(name="Не в избранном", owner=self.owner)
        self.other.favorites.add(self.project)
        self.client.force_login(self.other)
        response = self.client.get(reverse("projects:favorites"))
        self.assertEqual(list(response.context["projects"]), [self.project])
        self.assertNotContains(response, second.name)

    def test_favorites_are_private(self):
        self.other.favorites.add(self.project)
        self.client.force_login(self.owner)
        response = self.client.get(reverse("projects:favorites"))
        self.assertEqual(list(response.context["projects"]), [])
