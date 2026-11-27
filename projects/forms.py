from django import forms

from projects.models import Project
from users.validators import validate_github_url


class ProjectForm(forms.ModelForm):
    status = forms.ChoiceField(
        label="Статус",
        choices=[(Project.STATUS_OPEN, "Открыт"), (Project.STATUS_CLOSED, "Закрыт")],
    )

    github_url = forms.URLField(label="Ссылка на GitHub", required=False, assume_scheme="https")

    class Meta:
        model = Project
        fields = ("name", "description", "github_url", "status")
        labels = {
            "name": "Название проекта",
            "description": "Описание проекта",
        }

    def clean_github_url(self):
        github_url = self.cleaned_data.get("github_url", "")
        validate_github_url(github_url)
        return github_url
