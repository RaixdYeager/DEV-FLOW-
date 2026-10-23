from uuid import UUID

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient


class ProjectCreationTests(TestCase):
    def test_project_can_be_created_through_loopback_host(self):
        user = User.objects.create_user(
            username="project-owner",
            password="test-password",
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            "/api/accounts/projects/",
            {"name": "New project", "description": "", "deadline": None},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["name"], "New project")
        UUID(str(response.data["id"]))
