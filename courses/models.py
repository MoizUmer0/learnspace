from django.conf import settings
from django.db import models
from django.urls import reverse


class Course(models.Model):
    class Category(models.TextChoices):
        DEVELOPMENT = "development", "Development"
        DESIGN = "design", "Design"
        DATA = "data", "Data"

    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    level = models.CharField(max_length=20, choices=Level.choices, default=Level.BEGINNER)
    instructor = models.CharField(max_length=120)
    summary = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    hours = models.PositiveSmallIntegerField(default=1)

    # How the course card looks on the site.
    icon = models.CharField(max_length=4, help_text="Short text shown on the card, such as Py or JS.")
    card_background = models.CharField(max_length=7, default="#e6eedf", help_text="Hex colour, e.g. #e6eedf")
    card_text = models.CharField(max_length=7, default="#366047", help_text="Hex colour, e.g. #366047")

    is_published = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False, help_text="Show on the home page.")
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("courses:detail", args=[self.slug])

    @property
    def module_count(self):
        return self.modules.count()


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=160)
    summary = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.course}: {self.title}"


class Enrollment(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_modules = models.ManyToManyField(Module, blank=True, related_name="completed_by")

    class Meta:
        ordering = ["-enrolled_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "course"], name="unique_enrollment"),
        ]

    def __str__(self):
        return f"{self.user} in {self.course}"

    @property
    def progress_percent(self):
        total = self.course.modules.count()
        if not total:
            return 0
        return round(self.completed_modules.count() * 100 / total)
