from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Recipient(models.Model):
    email = models.EmailField("email", unique=True)
    full_name = models.CharField("Ф. И. О.", max_length=255)
    comment = models.TextField("комментарий", blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="владелец",
        on_delete=models.CASCADE,
        related_name="recipients",
    )

    class Meta:
        verbose_name = "получатель"
        verbose_name_plural = "получатели"
        permissions = [
            ("view_all_recipients", "Can view all recipients (manager)"),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}>"


class Message(models.Model):
    subject = models.CharField("тема письма", max_length=255)
    body = models.TextField("тело письма")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="владелец",
        on_delete=models.CASCADE,
        related_name="messages",
    )

    class Meta:
        verbose_name = "сообщение"
        verbose_name_plural = "сообщения"
        permissions = [
            ("view_all_messages", "Can view all messages (manager)"),
        ]

    def __str__(self) -> str:
        return self.subject


class Mailing(models.Model):
    STATUS_CREATED = "created"
    STATUS_RUNNING = "running"
    STATUS_FINISHED = "finished"
    STATUS_CHOICES = [
        (STATUS_CREATED, "Создана"),
        (STATUS_RUNNING, "Запущена"),
        (STATUS_FINISHED, "Завершена"),
    ]

    start_time = models.DateTimeField("дата и время начала отправки")
    end_time = models.DateTimeField("дата и время окончания отправки")
    status = models.CharField(
        "статус",
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_CREATED,
    )
    message = models.ForeignKey(
        Message,
        verbose_name="сообщение",
        on_delete=models.CASCADE,
        related_name="mailings",
    )
    recipients = models.ManyToManyField(
        Recipient,
        verbose_name="получатели",
        related_name="mailings",
        blank=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="владелец",
        on_delete=models.CASCADE,
        related_name="mailings",
    )
    is_active = models.BooleanField("активна", default=True)

    class Meta:
        verbose_name = "рассылка"
        verbose_name_plural = "рассылки"
        permissions = [
            ("view_all_mailings", "Can view all mailings (manager)"),
            ("disable_mailings", "Can disable mailings"),
        ]

    def __str__(self) -> str:
        return f"Рассылка #{self.pk} ({self.get_status_display()})"

    def clean(self) -> None:
        """
        Validation rules from the technical specification:
        - start_time can't be in the past
        - start_time must be earlier than end_time
        """

        now = timezone.now()
        if self.start_time and self.start_time < now:
            raise ValidationError({"start_time": "Время начала не может быть в прошлом."})
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError(
                {"end_time": "Время окончания должно быть позже времени начала."}
            )

    def update_status(self) -> None:
        now = timezone.now()
        new_status = self.status
        if now < self.start_time:
            new_status = self.STATUS_CREATED
        elif self.start_time <= now <= self.end_time:
            new_status = self.STATUS_RUNNING
        else:
            new_status = self.STATUS_FINISHED

        if new_status != self.status:
            self.status = new_status
            self.save(update_fields=["status"])


class MailingAttempt(models.Model):
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_SUCCESS, "Успешно"),
        (STATUS_FAILED, "Не успешно"),
    ]

    attempt_time = models.DateTimeField("время попытки", auto_now_add=True)
    status = models.CharField("статус", max_length=10, choices=STATUS_CHOICES)
    server_response = models.TextField("ответ почтового сервера", blank=True)
    mailing = models.ForeignKey(
        Mailing,
        verbose_name="рассылка",
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    recipient = models.ForeignKey(
        Recipient,
        verbose_name="получатель",
        on_delete=models.CASCADE,
        related_name="attempts",
    )

    class Meta:
        verbose_name = "попытка рассылки"
        verbose_name_plural = "попытки рассылок"

    def __str__(self) -> str:
        return f"Попытка {self.mailing_id} -> {self.recipient.email} ({self.get_status_display()})"

