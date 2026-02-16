from django.core.management.base import BaseCommand
from django.utils import timezone

from mailings.models import Mailing
from mailings.services import send_mailing


class Command(BaseCommand):
    help = "Send all active mailings that are allowed by time window."

    def handle(self, *args, **options):  # noqa: ANN002, ANN003
        now = timezone.now()
        qs = Mailing.objects.filter(is_active=True, start_time__lte=now, end_time__gte=now)

        if not qs.exists():
            self.stdout.write("Нет рассылок для отправки.")
            return

        for mailing in qs:
            try:
                result = send_mailing(mailing)
                self.stdout.write(
                    self.style.SUCCESS(
                        (
                            f"Mailing #{mailing.pk}: attempted={result.attempted}, "
                            f"success={result.success}, failed={result.failed}"
                        )
                    )
                )
            except ValueError as exc:
                self.stdout.write(
                    self.style.WARNING(f"Mailing #{mailing.pk}: skipped ({exc})")
                )

