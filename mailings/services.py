from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Mailing, MailingAttempt


@dataclass(frozen=True)
class SendResult:
    attempted: int
    success: int
    failed: int


def send_mailing(mailing: Mailing) -> SendResult:
    """
    Send a mailing right now (manual or command-driven).

    How it works:
    - checks time window and `is_active`
    - sends email to each recipient via Django `send_mail`
    - writes a MailingAttempt record for each recipient with success/fail status
    """

    mailing.update_status()
    now = timezone.now()

    if not mailing.is_active:
        raise ValueError("Рассылка отключена менеджером.")
    if not (mailing.start_time <= now <= mailing.end_time):
        raise ValueError("Сейчас нельзя отправлять: текущее время вне окна start_time/end_time.")

    attempted = 0
    success = 0
    failed = 0

    recipients = mailing.recipients.all()
    for recipient in recipients:
        attempted += 1
        try:
            sent = send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
                recipient_list=[recipient.email],
                fail_silently=False,
            )
            if sent:
                success += 1
                MailingAttempt.objects.create(
                    mailing=mailing,
                    recipient=recipient,
                    status=MailingAttempt.STATUS_SUCCESS,
                    server_response="OK",
                )
            else:
                failed += 1
                MailingAttempt.objects.create(
                    mailing=mailing,
                    recipient=recipient,
                    status=MailingAttempt.STATUS_FAILED,
                    server_response="send_mail вернул 0 (не отправлено)",
                )
        except Exception as exc:  # noqa: BLE001
            failed += 1
            MailingAttempt.objects.create(
                mailing=mailing,
                recipient=recipient,
                status=MailingAttempt.STATUS_FAILED,
                server_response=str(exc),
            )

    return SendResult(attempted=attempted, success=success, failed=failed)

