from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create (or update) 'Менеджеры' group and assign required permissions."

    def handle(self, *args, **options):  # noqa: ANN002, ANN003
        group, _created = Group.objects.get_or_create(name="Менеджеры")

        codenames = [
            # Mailings app (custom)
            "view_all_recipients",
            "view_all_messages",
            "view_all_mailings",
            "disable_mailings",
            # Users app (default perms for model User)
            "view_user",
            "change_user",
        ]

        perms = Permission.objects.filter(codename__in=codenames)
        group.permissions.set(perms)
        self.stdout.write(self.style.SUCCESS("Группа 'Менеджеры' создана/обновлена."))

