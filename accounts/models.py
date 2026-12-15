from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Users sign in with their email address instead of a username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("A superuser needs is_staff=True and is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Interest(models.TextChoices):
        WEB_DEV = "web-dev", "Web Development (HTML, CSS, JS)"
        UI_UX = "ui-ux", "UI/UX Interface Design"
        PYTHON = "python", "Python Programming"
        DATA = "data", "Data Analytics"
        OTHER = "other", "General / Exploring"

    username = None
    email = models.EmailField("email address", unique=True)
    interest = models.CharField(
        "what they want to learn first",
        max_length=20,
        choices=Interest.choices,
        default=Interest.OTHER,
    )

    firebase_uid = models.CharField(
        "Firebase user ID",
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        help_text="Set when the person signs in through Firebase.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email
