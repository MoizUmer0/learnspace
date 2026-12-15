# LearnSpace backend (Django)

A Python and Django backend for the LearnSpace site. It serves the same pages
as the static HTML files in the folder above, and makes them work:

- **Accounts:** sign up, sign in, "Keep me signed in", sign out and
  "Forgot password?". With Firebase set up (see below), these go through
  Firebase Authentication and "Continue with Google" appears. Without it,
  Django's own email and password sign-in is used.
- **Courses:** stored in the database and managed from the admin. The six
  courses from the original site are added automatically. Each course has a
  page with its modules.
- **Enrolment and progress:** signed-in students enroll in a course, tick off
  modules, and see their progress under **My learning**.
- **Contact form:** messages are saved and shown in the admin. An email
  notification can be turned on too.
- **Admin dashboard** at `/admin/` for users, courses, modules, enrolments and
  contact messages.

## Run it on Windows

You need Python 3.10 or newer (`python --version`).

```powershell
cd $HOME\Desktop\lms\backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # your admin login (email + password)
python manage.py runserver
```

Then open http://127.0.0.1:8000/ and the admin at http://127.0.0.1:8000/admin/.

On macOS or Linux, use `source .venv/bin/activate` in place of the
`.venv\Scripts\activate` line.

Run the tests with `python manage.py test`.

## Pages

| Address | Page |
| --- | --- |
| `/` | Home (shows courses marked "featured") |
| `/about/` | About |
| `/courses/` | All courses, with category filter (`?category=design`) |
| `/courses/<slug>/` | One course, with enroll button and modules |
| `/courses/my-learning/` | The signed-in student's courses and progress |
| `/contact/` | Help and contact form |
| `/accounts/register/`, `/accounts/login/` | Sign up and sign in |
| `/accounts/password-reset/` | Forgot password (Django) |
| `/accounts/firebase/password-reset/` | Forgot password (Firebase) |
| `/accounts/firebase/session/` | Where the browser sends the Firebase token (not a page) |
| `/admin/` | Admin dashboard (staff only) |

## Project layout

```
backend/
  manage.py
  learnspace/      settings and main URL list
  accounts/        custom user (signs in with email), sign up and sign in,
                   firebase.py checks Firebase tokens
  courses/         Course, Module and Enrollment models, pages, seed data
  contact/         ContactMessage model and contact form
  templates/       the HTML pages, made from the original files
  static/js/       the original scripts, updated to work with the server
```

## Firebase sign-in

Firebase handles accounts: the browser signs in with Firebase (email and
password, or Google), then sends the Firebase ID token to Django. Django
checks the token with the Firebase Admin SDK, creates or finds the matching
LearnSpace user, and signs them in. Courses, enrolments and contact messages
stay in Django's database, and the admin keeps working as before.

### One-time setup in the Firebase console

1. Go to https://console.firebase.google.com/ and create a project (or open
   an existing one).
2. **Build > Authentication > Get started.** Under **Sign-in method**, turn on
   **Email/Password** and **Google**.
3. **Authentication > Settings > Authorized domains:** `localhost` is there by
   default. Add your real domain when you put the site online. Open the site
   at `http://localhost:8000/` (not `127.0.0.1`) while testing, or add
   `127.0.0.1` to this list too.
4. **Project settings (gear icon) > General > Your apps:** add a **Web app**.
   Copy the `firebaseConfig` values it shows into a file named
   `firebase-web-config.json` next to `manage.py`, written as JSON:

   ```json
   {
     "apiKey": "...",
     "authDomain": "your-project.firebaseapp.com",
     "projectId": "your-project",
     "storageBucket": "your-project.firebasestorage.app",
     "messagingSenderId": "...",
     "appId": "..."
   }
   ```

5. **Project settings > Service accounts > Generate new private key.** Save the
   downloaded file next to `manage.py` as `firebase-service-account.json`.
   This file is a secret: don't share it or put it in git (it's already in
   `.gitignore`).
6. Restart `python manage.py runserver`. The sign-in pages now use Firebase.

On a server you can use environment variables instead of the two files:
`FIREBASE_WEB_CONFIG` (the JSON text) and `FIREBASE_CREDENTIALS` (the path to
the key file).

### How accounts work with Firebase

- New sign-ups are created in Firebase and get a verification email. A
  matching LearnSpace user is created on their first sign-in.
- If someone already had a LearnSpace account with the same email, it's
  linked to their Firebase account only once Firebase has confirmed they own
  that email (for example by signing in with Google). This stops anyone from
  taking over an account by signing up with someone else's address.
- "Forgot password?" sends Firebase's reset email.
- Your admin account from `createsuperuser` still signs in at `/admin/` with
  its Django password.
- Turning off a user in the Django admin (unticking **Active**) blocks them
  from the site even if Firebase still lets them sign in.

## Settings for a live server

Locally everything works with no setup. Emails (password resets) are printed
in the terminal instead of being sent. For a real server, set these
environment variables:

| Variable | What it does |
| --- | --- |
| `DJANGO_SECRET_KEY` | A long random secret. Required on a live server. |
| `DJANGO_DEBUG` | Set to `false` on a live server. |
| `DJANGO_ALLOWED_HOSTS` | Your domain, e.g. `learnspace.example.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | e.g. `https://learnspace.example.com` |
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` to send real email |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_EMAIL_USE_TLS` | Your mail server |
| `DJANGO_DEFAULT_FROM_EMAIL` | The "from" address on emails |
| `DJANGO_CONTACT_NOTIFY_EMAIL` | Where to send a copy of each contact message |
| `FIREBASE_WEB_CONFIG` | Firebase web app config as JSON (instead of `firebase-web-config.json`) |
| `FIREBASE_CREDENTIALS` | Path to the Firebase service account key (instead of `firebase-service-account.json`) |

Before going live, also run `python manage.py collectstatic`, use a
production server such as gunicorn or waitress, and replace the Tailwind CDN
script in `templates/base.html` with a proper Tailwind build (the CDN script
is meant for development only).

## Notes

- The original HTML files in the `lms` folder were not changed. The Django
  versions of the pages live in `backend/templates/`.
- The module titles and one-line summaries of the six starter courses were
  written as placeholders. Edit them in the admin.
