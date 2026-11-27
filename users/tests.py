import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from projects.models import Project
from team_finder.testing import MediaIsolatedTestCase, create_user
from users.models import User


class UserModelTests(MediaIsolatedTestCase):
    def test_avatar_is_generated_on_creation(self):
        user = create_user("a@example.com", name="Анна")
        self.assertTrue(user.avatar.name.startswith("avatars/avatar_"))
        with Image.open(user.avatar.path) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size[0], image.size[1])

    def test_email_is_stored_in_lower_case_and_is_login_field(self):
        user = create_user("Mixed@Example.COM")
        self.assertEqual(user.email, "mixed@example.com")
        self.assertEqual(User.USERNAME_FIELD, "email")

    def test_existing_avatar_is_not_replaced_on_save(self):
        user = create_user("b@example.com")
        avatar_name = user.avatar.name
        user.about = "новое описание"
        user.save()
        user.refresh_from_db()
        self.assertEqual(user.avatar.name, avatar_name)

    def test_superuser_flags(self):
        admin = User.objects.create_superuser(
            email="root@example.com", password="pass12345", name="Root", surname="Admin"
        )
        self.assertTrue(admin.is_staff and admin.is_superuser and admin.is_active)


class AuthViewsTests(MediaIsolatedTestCase):
    def test_register_page_opens(self):
        self.assertEqual(self.client.get(reverse("users:register")).status_code, 200)

    def test_register_creates_user_and_redirects_to_login(self):
        response = self.client.post(reverse("users:register"), {
            "name": "Мария", "surname": "Иванова",
            "email": "Maria@Example.com", "password": "pass12345",
        })
        self.assertRedirects(response, "/users/login/")
        user = User.objects.get(email="maria@example.com")
        self.assertTrue(user.check_password("pass12345"))
        self.assertTrue(user.avatar)

    def test_register_rejects_duplicate_email_and_missing_fields(self):
        create_user("dup@example.com")
        response = self.client.post(reverse("users:register"), {
            "name": "Имя", "surname": "Фамилия",
            "email": "DUP@example.com", "password": "x12345678",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        response = self.client.post(reverse("users:register"), {"email": "new@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_login_success_redirects_to_main_page(self):
        create_user("login@example.com", password="secret12345")
        response = self.client.post(
            reverse("users:login"), {"email": "login@example.com", "password": "secret12345"}
        )
        self.assertRedirects(response, "/projects/list/", fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)

    def test_login_wrong_password_shows_error(self):
        create_user("login@example.com", password="secret12345")
        response = self.client.post(
            reverse("users:login"), {"email": "login@example.com", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Неверный имейл или пароль")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_next_parameter_only_for_local_urls(self):
        create_user("login@example.com", password="secret12345")
        data = {"email": "login@example.com", "password": "secret12345"}
        response = self.client.post(reverse("users:login") + "?next=https://evil.com", data)
        self.assertRedirects(response, "/projects/list/", fetch_redirect_response=False)

    def test_logout_redirects_to_main_page(self):
        user = create_user("out@example.com")
        self.client.force_login(user)
        response = self.client.get(reverse("users:logout"))
        self.assertRedirects(response, "/projects/list/", fetch_redirect_response=False)
        self.assertNotIn("_auth_user_id", self.client.session)


class ProfileTests(MediaIsolatedTestCase):
    def setUp(self):
        self.user = create_user("me@example.com", name="Мария", surname="Иванова")
        self.client.force_login(self.user)

    def _post_profile(self, **overrides):
        data = {"name": "Мария", "surname": "Иванова", "about": "", "phone": "", "github_url": ""}
        data.update(overrides)
        return self.client.post(reverse("users:edit-profile"), data)

    def test_profile_page_shows_data(self):
        response = self.client.get(reverse("users:detail", args=[self.user.pk]))
        self.assertContains(response, "Мария")
        self.assertContains(response, "me@example.com")
        self.assertEqual(self.client.get("/users/999999/").status_code, 404)

    def test_edit_profile_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("users:edit-profile"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/users/login/"))

    def test_edit_profile_saves_and_redirects_to_profile(self):
        response = self._post_profile(
            name="Маша", about="Привет", phone="89991112233",
            github_url="https://github.com/masha",
        )
        self.assertRedirects(response, f"/users/{self.user.pk}/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "Маша")
        self.assertEqual(self.user.phone, "+79991112233")
        self.assertEqual(self.user.github_url, "https://github.com/masha")

    def test_phone_format_is_validated(self):
        for bad in ("123", "+89991112233", "7999111223", "8999111223a"):
            response = self._post_profile(phone=bad)
            self.assertEqual(response.status_code, 200, bad)
            self.assertContains(response, "формате 8XXXXXXXXXX")

    def test_phone_must_be_unique_across_formats(self):
        create_user("other@example.com", phone="+79991112233")
        response = self._post_profile(phone="89991112233")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "уже используется")
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "")

    def test_users_without_phone_do_not_conflict(self):
        create_user("other@example.com")
        response = self._post_profile(name="Новое имя")
        self.assertEqual(response.status_code, 302)

    def test_github_url_must_lead_to_github(self):
        for bad in ("https://gitlab.com/user", "https://evilgithub.com/user", "не ссылка"):
            response = self._post_profile(github_url=bad)
            self.assertEqual(response.status_code, 200, bad)
        self.assertEqual(
            self._post_profile(github_url="https://github.com/user").status_code, 302
        )

    def test_github_url_without_scheme_gets_https(self):
        self.assertEqual(self._post_profile(github_url="github.com/user").status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.github_url, "https://github.com/user")

    def test_avatar_can_be_replaced(self):
        buffer = io.BytesIO()
        Image.new("RGB", (10, 10), "red").save(buffer, format="PNG")
        upload = SimpleUploadedFile("me.png", buffer.getvalue(), content_type="image/png")
        old_name = self.user.avatar.name
        response = self._post_profile(avatar=upload)
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.avatar.name, old_name)

    def test_change_password(self):
        response = self.client.post(reverse("users:change-password"), {
            "old_password": "pass12345", "new_password1": "newpass98765",
            "new_password2": "newpass98765",
        })
        self.assertRedirects(response, f"/users/{self.user.pk}/", fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpass98765"))
        self.assertIn("_auth_user_id", self.client.session)  # сессия сохранилась

    def test_change_password_wrong_old_password(self):
        response = self.client.post(reverse("users:change-password"), {
            "old_password": "wrong", "new_password1": "newpass98765",
            "new_password2": "newpass98765",
        })
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("pass12345"))


class UserListTests(MediaIsolatedTestCase):
    def setUp(self):
        self.me = create_user("me@example.com")
        self.alice = create_user("alice@example.com")
        self.bob = create_user("bob@example.com")
        self.carol = create_user("carol@example.com")
        # Проекты Алисы и Боба; я участвую в проекте Алисы, лайкаю проект Боба.
        self.alice_project = Project.objects.create(name="Проект Алисы", owner=self.alice)
        self.alice_project.participants.add(self.alice, self.me)
        self.bob_project = Project.objects.create(name="Проект Боба", owner=self.bob)
        self.bob_project.participants.add(self.bob)
        self.me.favorites.add(self.bob_project)
        # Мой проект: участвует Кэрол, нравится Алисе.
        self.my_project = Project.objects.create(name="Мой проект", owner=self.me)
        self.my_project.participants.add(self.me, self.carol)
        self.alice.favorites.add(self.my_project)

    def _list(self, **params):
        response = self.client.get(reverse("users:list"), params)
        self.assertEqual(response.status_code, 200)
        return response

    def _emails(self, response):
        return [user.email for user in response.context["page_obj"]]

    def test_ordered_by_id_and_paginated_by_12(self):
        for i in range(10):
            create_user(f"extra{i}@example.com")
        response = self._list()
        self.assertEqual(len(response.context["page_obj"]), 12)
        ids = [user.pk for user in response.context["page_obj"]]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(self._list(page=2).context["page_obj"]), 2)

    def test_filter_is_ignored_for_anonymous(self):
        response = self._list(filter="participants-of-my-projects")
        self.assertEqual(len(self._emails(response)), User.objects.count())
        self.assertEqual(response.context["active_filter"], "")

    def test_filter_owners_of_favorite_projects(self):
        self.client.force_login(self.me)
        response = self._list(filter="owners-of-favorite-projects")
        self.assertEqual(self._emails(response), ["bob@example.com"])
        self.assertEqual(response.context["active_filter"], "owners-of-favorite-projects")

    def test_filter_owners_of_participating_projects(self):
        self.client.force_login(self.me)
        response = self._list(filter="owners-of-participating-projects")
        self.assertEqual(self._emails(response), ["alice@example.com"])

    def test_filter_interested_in_my_projects(self):
        self.client.force_login(self.me)
        response = self._list(filter="interested-in-my-projects")
        self.assertEqual(self._emails(response), ["alice@example.com"])

    def test_filter_participants_of_my_projects(self):
        self.client.force_login(self.me)
        response = self._list(filter="participants-of-my-projects")
        self.assertEqual(self._emails(response), ["carol@example.com"])

    def test_unknown_filter_shows_everyone(self):
        self.client.force_login(self.me)
        response = self._list(filter="nonsense")
        self.assertEqual(len(self._emails(response)), User.objects.count())
        self.assertEqual(response.context["active_filter"], "")
