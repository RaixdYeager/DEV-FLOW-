import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Idempotently create a Django superuser from "
        "DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL, and "
        "DJANGO_SUPERUSER_PASSWORD environment variables."
    )

    def handle(self, *args, **options):
        username = (os.environ.get("DJANGO_SUPERUSER_USERNAME") or "").strip()
        email = (os.environ.get("DJANGO_SUPERUSER_EMAIL") or "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD") or ""

        if not username or not password:
            self.stdout.write(
                "Skipping superuser creation (DJANGO_SUPERUSER_USERNAME/"
                "DJANGO_SUPERUSER_PASSWORD not set)."
            )
            return

        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Superuser '{username}' already exists.")
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(
            self.style.SUCCESS(f"Created superuser '{username}'.")
        )
