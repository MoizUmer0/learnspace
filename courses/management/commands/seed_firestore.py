from django.conf import settings
from django.core.management.base import BaseCommand

from learnspace.seed import seed_courses
from learnspace.store import get_store


class Command(BaseCommand):
    help = "Adds the six starter courses to Firestore. Courses already there are left alone."

    def add_arguments(self, parser):
        parser.add_argument(
            "--overwrite", action="store_true",
            help="Replace courses that already exist with the starter versions.",
        )

    def handle(self, *args, overwrite=False, **options):
        if settings.DATA_BACKEND != "firestore":
            self.stderr.write("Firestore isn't set up: add firebase-service-account.json next to manage.py first.")
            return
        written = seed_courses(get_store(), overwrite=overwrite)
        if written:
            self.stdout.write(self.style.SUCCESS(f"Added {len(written)} course(s): {', '.join(written)}"))
        else:
            self.stdout.write("All starter courses are already in Firestore.")
