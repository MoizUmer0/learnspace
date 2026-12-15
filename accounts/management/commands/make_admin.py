from django.core.management.base import BaseCommand, CommandError

from learnspace.store import get_store


class Command(BaseCommand):
    help = (
        "Makes an account an admin, so it sees the Admin link and the admin pages. "
        "The person must have signed up on the site first."
    )

    def add_arguments(self, parser):
        parser.add_argument("email", help="The email address the person signed up with.")
        parser.add_argument("--remove", action="store_true", help="Take admin access away instead.")

    def handle(self, email, remove=False, **options):
        store = get_store()
        uid, profile = store.find_user_by_email(email)
        if uid is None:
            raise CommandError(f"No account uses {email}. Sign up on the site with that email first.")
        store.save_user_profile(uid, {"is_staff": not remove})
        if remove:
            self.stdout.write(self.style.SUCCESS(f"{email} is no longer an admin."))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"{email} is now an admin. Open /admin/ (for example http://127.0.0.1:8000/admin/) and sign in."
            ))
