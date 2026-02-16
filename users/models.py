from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import UserManager


class User(AbstractUser):
    username = None

    email = models.EmailField("email", unique=True)
    avatar = models.ImageField("аватар", upload_to="avatars/", blank=True, null=True)
    phone = models.CharField("номер телефона", max_length=20, blank=True)
    country = models.CharField("страна", max_length=100, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self) -> str:
        return self.email

