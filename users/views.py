from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views import View
from django.views.generic import FormView, TemplateView, UpdateView

from .forms import UserProfileForm, UserRegistrationForm

User = get_user_model()


class RegisterView(FormView):
    template_name = "users/register.html"
    form_class = UserRegistrationForm
    success_url = reverse_lazy("users:login")

    def form_valid(self, form: UserRegistrationForm) -> HttpResponse:
        user = form.save(commit=False)
        user.is_active = False  # activation by email
        user.save()

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        activation_url = self.request.build_absolute_uri(
            reverse("users:activate", kwargs={"uidb64": uid, "token": token})
        )

        subject = "Активация аккаунта"
        message = render_to_string(
            "users/emails/activation_email.txt",
            {"user": user, "activation_url": activation_url},
        )
        send_mail(
            subject=subject,
            message=message,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[user.email],
            fail_silently=True,
        )

        messages.success(
            self.request,
            "Аккаунт создан. Проверьте email и перейдите по ссылке для активации.",
        )
        return super().form_valid(form)


class ActivateUserView(View):
    def get(self, request: HttpRequest, uidb64: str, token: str) -> HttpResponse:
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
        except Exception as exc:  # noqa: BLE001
            raise Http404("Некорректная ссылка активации") from exc

        user = get_object_or_404(User, pk=uid)
        if default_token_generator.check_token(user, token):
            user.is_active = True
            user.save(update_fields=["is_active"])
            messages.success(request, "Аккаунт активирован. Теперь можно войти.")
        else:
            messages.error(request, "Ссылка активации недействительна или устарела.")
        return redirect("users:login")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "users/profile_detail.html"


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = UserProfileForm
    template_name = "users/profile_edit.html"
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):  # noqa: ANN001
        return self.request.user


class UserListView(PermissionRequiredMixin, TemplateView):
    """
    Manager feature: list all users.
    """

    permission_required = "users.view_user"
    raise_exception = True
    template_name = "users/user_list.html"

    def get_context_data(self, **kwargs):  # noqa: ANN003
        ctx = super().get_context_data(**kwargs)
        ctx["users"] = User.objects.all().order_by("email")
        return ctx


class UserToggleActiveView(PermissionRequiredMixin, View):
    """
    Manager feature: block/unblock users by toggling `is_active`.
    """

    permission_required = "users.change_user"
    raise_exception = True

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        user = get_object_or_404(User, pk=pk)
        if user.pk == request.user.pk:
            messages.error(request, "Нельзя заблокировать самого себя.")
            return redirect("users:user_list")

        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        messages.success(request, "Статус пользователя обновлён.")
        return redirect("users:user_list")
