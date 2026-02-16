from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import cache_page
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from .forms import MailingForm, MessageForm, RecipientForm
from .models import Mailing, MailingAttempt, Message, Recipient
from .services import send_mailing


@method_decorator(cache_page(60 * 5), name="dispatch")
class IndexView(TemplateView):
    """
    Home page with key metrics from the technical specification.
    """

    template_name = "mailings/index.html"

    def get_context_data(self, **kwargs):  # noqa: ANN003
        ctx = super().get_context_data(**kwargs)
        now = timezone.now()

        total_mailings = Mailing.objects.count()
        active_mailings_count = Mailing.objects.filter(
            start_time__lte=now,
            end_time__gte=now,
            status=Mailing.STATUS_RUNNING,
            is_active=True,
        ).count()
        unique_recipients_count = Recipient.objects.count()

        ctx.update(
            total_mailings=total_mailings,
            active_mailings_count=active_mailings_count,
            unique_recipients_count=unique_recipients_count,
        )
        return ctx


class UserReportView(LoginRequiredMixin, TemplateView):
    """
    Per-user statistics page:
    - successful/failed attempts count
    - total sent attempts
    - per mailing breakdown
    """

    template_name = "mailings/reports.html"

    def get_context_data(self, **kwargs):  # noqa: ANN003
        ctx = super().get_context_data(**kwargs)
        user = self.request.user

        attempts = MailingAttempt.objects.filter(mailing__owner=user)
        ctx["attempts_total"] = attempts.count()
        ctx["attempts_success"] = attempts.filter(status=MailingAttempt.STATUS_SUCCESS).count()
        ctx["attempts_failed"] = attempts.filter(status=MailingAttempt.STATUS_FAILED).count()

        ctx["mailings_stats"] = (
            Mailing.objects.filter(owner=user)
            .annotate(
                attempts_success=Count(
                    "attempts",
                    filter=Q(attempts__status=MailingAttempt.STATUS_SUCCESS),
                ),
                attempts_failed=Count(
                    "attempts",
                    filter=Q(attempts__status=MailingAttempt.STATUS_FAILED),
                ),
                attempts_total=Count("attempts"),
            )
            .order_by("-id")
        )
        return ctx


# --- Recipients (clients) ---


class RecipientListView(LoginRequiredMixin, ListView):
    model = Recipient
    template_name = "mailings/recipients/recipient_list.html"

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner").order_by("-id")
        if self.request.user.has_perm("mailings.view_all_recipients"):
            return qs
        return qs.filter(owner=self.request.user)


class RecipientDetailView(LoginRequiredMixin, DetailView):
    model = Recipient
    template_name = "mailings/recipients/recipient_detail.html"

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner")
        if self.request.user.has_perm("mailings.view_all_recipients"):
            return qs
        return qs.filter(owner=self.request.user)


class RecipientCreateView(LoginRequiredMixin, CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = "mailings/recipients/recipient_form.html"
    success_url = reverse_lazy("mailings:recipient_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class RecipientUpdateView(LoginRequiredMixin, UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = "mailings/recipients/recipient_form.html"
    success_url = reverse_lazy("mailings:recipient_list")

    def get_queryset(self):
        # Managers can view чужие данные, но не редактировать/удалять.
        return super().get_queryset().filter(owner=self.request.user)


class RecipientDeleteView(LoginRequiredMixin, DeleteView):
    model = Recipient
    template_name = "mailings/recipients/recipient_confirm_delete.html"
    success_url = reverse_lazy("mailings:recipient_list")

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


# --- Messages ---


class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = "mailings/messages/message_list.html"

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner").order_by("-id")
        if self.request.user.has_perm("mailings.view_all_messages"):
            return qs
        return qs.filter(owner=self.request.user)


class MessageDetailView(LoginRequiredMixin, DetailView):
    model = Message
    template_name = "mailings/messages/message_detail.html"

    def get_queryset(self):
        qs = super().get_queryset().select_related("owner")
        if self.request.user.has_perm("mailings.view_all_messages"):
            return qs
        return qs.filter(owner=self.request.user)


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = "mailings/messages/message_form.html"
    success_url = reverse_lazy("mailings:message_list")

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = "mailings/messages/message_form.html"
    success_url = reverse_lazy("mailings:message_list")

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


class MessageDeleteView(LoginRequiredMixin, DeleteView):
    model = Message
    template_name = "mailings/messages/message_confirm_delete.html"
    success_url = reverse_lazy("mailings:message_list")

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


# --- Mailings ---


class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = "mailings/mailings/mailing_list.html"

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .select_related("owner", "message")
            .prefetch_related("recipients")
            .order_by("-id")
        )
        if self.request.user.has_perm("mailings.view_all_mailings"):
            return qs
        return qs.filter(owner=self.request.user)


class MailingDetailView(LoginRequiredMixin, DetailView):
    model = Mailing
    template_name = "mailings/mailings/mailing_detail.html"

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .select_related("owner", "message")
            .prefetch_related("recipients")
        )
        if self.request.user.has_perm("mailings.view_all_mailings"):
            return qs
        return qs.filter(owner=self.request.user)

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()
        return obj


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = "mailings/mailings/mailing_form.html"
    success_url = reverse_lazy("mailings:mailing_list")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # user can only pick their own data
        form.fields["message"].queryset = Message.objects.filter(owner=self.request.user)
        form.fields["recipients"].queryset = Recipient.objects.filter(owner=self.request.user)
        return form

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        self.object.update_status()
        return response


class MailingUpdateView(LoginRequiredMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = "mailings/mailings/mailing_form.html"
    success_url = reverse_lazy("mailings:mailing_list")

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["message"].queryset = Message.objects.filter(owner=self.request.user)
        form.fields["recipients"].queryset = Recipient.objects.filter(owner=self.request.user)
        return form


class MailingDeleteView(LoginRequiredMixin, DeleteView):
    model = Mailing
    template_name = "mailings/mailings/mailing_confirm_delete.html"
    success_url = reverse_lazy("mailings:mailing_list")

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


class MailingSendView(LoginRequiredMixin, View):
    """
    Manual send from the web interface.
    """

    def post(self, request, pk: int):
        mailing = get_object_or_404(Mailing, pk=pk, owner=request.user)
        try:
            result = send_mailing(mailing)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("mailings:mailing_detail", pk=mailing.pk)

        messages.success(
            request,
            f"Отправка завершена. Попыток: {result.attempted}, успешно: {result.success}, ошибок: {result.failed}.",
        )
        return redirect("mailings:mailing_detail", pk=mailing.pk)


class MailingToggleActiveView(PermissionRequiredMixin, View):
    """
    Manager feature: disable/enable a mailing.
    """

    permission_required = "mailings.disable_mailings"
    raise_exception = True

    def post(self, request, pk: int):
        mailing = get_object_or_404(Mailing, pk=pk)
        mailing.is_active = not mailing.is_active
        mailing.save(update_fields=["is_active"])
        messages.success(request, "Статус рассылки обновлён.")
        return redirect("mailings:mailing_detail", pk=pk)


# --- Attempts ---


class AttemptListView(LoginRequiredMixin, ListView):
    model = MailingAttempt
    template_name = "mailings/attempts/attempt_list.html"

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .select_related("mailing", "recipient", "mailing__owner")
            .order_by("-attempt_time")
        )
        if self.request.user.has_perm("mailings.view_all_mailings"):
            return qs
        return qs.filter(mailing__owner=self.request.user)
