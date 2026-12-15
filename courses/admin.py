from django.contrib import admin

from .models import Course, Enrollment, Module


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "level", "instructor", "hours", "is_published", "is_featured", "sort_order"]
    list_editable = ["is_published", "is_featured", "sort_order"]
    list_filter = ["category", "level", "is_published", "is_featured"]
    search_fields = ["title", "instructor"]
    prepopulated_fields = {"slug": ["title"]}
    inlines = [ModuleInline]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["user", "course", "enrolled_at"]
    list_filter = ["course"]
    search_fields = ["user__email", "course__title"]
    filter_horizontal = ["completed_modules"]
