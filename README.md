# LearnSpace backend (Django + Firebase)

A Python and Django backend for the LearnSpace online learning site. It turns
the original static HTML pages into a working site. Firebase
does both jobs a database would: **Firebase Authentication** for accounts and
**Cloud Firestore** for all data. There is no SQLite or any other local
database.

- **Accounts:** sign up, sign in (email and password, or Google), "Keep me
  signed in", sign out and "Forgot password?", all through Firebase.
- **Student and teacher accounts:** a slider on the sign-in and sign-up pages
  picks the account type. Signing in with the slider on the wrong side is
  refused with a message saying which way to move it.
- **Teaching:** teachers get a **My teaching** page (`/teach/`) where they
  create courses, add, rename, reorder and remove modules, and publish or keep
  a course as a draft. They can only edit their own courses.
- **Courses:** stored in Firestore. Teachers' courses come from the site; the
  six starter courses can be edited in the Firebase console. Each course has a
  page with its modules.
- **Enrolment and progress:** signed-in students enroll in a course, tick off
  modules, and see their progress under **My learning**.
- **Contact form:** messages are saved to Firestore. An email notification can
  be turned on too.
- **Admin pages** (`/admin/`): for accounts with `is_staff` set. An
  overview with counts; every student and teacher, with buttons to approve
  teachers, change someone between student and teacher, make or remove admins
  and turn accounts off or on; every course (including drafts and the six
  starter courses) to edit, publish, unpublish, show on the home page or
  delete; and the contact messages, which can be marked as handled.
- **Teacher approval:** new teacher sign-ups wait for an admin to approve them
  before they can create courses.

## Run it on Windows

You need Python 3.10 or newer (`python --version`), and the two Firebase files
next to `manage.py` (see "Firebase" below).

```powershell
git clone https://github.com/MoizUmer0/learnspace.git
cd learnspace
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py seed_firestore    # adds the six starter courses (safe to re-run)
python manage.py runserver
```

Then open http://localhost:8000/.

On macOS or Linux, use `source .venv/bin/activate` in place of the
`.venv\Scripts\activate` line.

There's no `migrate` step: Django has no database here, so there are no
migrations. If an old `db.sqlite3` file is still in the folder you can delete
it, because nothing uses it.

Run the tests with `python manage.py test` (77 tests). They use an in-memory copy of the
data and never touch your real Firestore database.

## Make yourself an admin

Sign up on the site first, then run this in the `backend` folder with your
email address:

```powershell
.venv\Scripts\python manage.py make_admin you@example.com
```

Then open http://127.0.0.1:8000/admin/. It asks you to sign in with an admin account (email and password, or Google) and only lets admins in; anyone else is refused. After that you land on the admin page, and an **Admin** button is at the top of every page. Admins are shown as admins, not students, in the lists. Add
`--remove` to take admin access away. Admins can also make other people
admins from the admin pages.

## Pages

| Address | Page |
| --- | --- |
| `/` | Home (shows courses marked "featured") |
| `/about/` | About |
| `/courses/` | All courses, with category filter (`?category=design`) |
| `/courses/<slug>/` | One course, with enroll button and modules |
| `/courses/my-learning/` | The signed-in student's courses and progress |
| `/contact/` | Help and contact form |
| `/teach/` | A teacher's courses, with student counts |
| `/teach/new/`, `/teach/<slug>/edit/` | Create or edit a course and its modules |
| `/admin/login/` | Admin sign-in (admin accounts only) |
| `/admin/` | Admin overview; also `people/`, `courses/` and `messages/` (the old `/admin-panel/` address redirects here) |
| `/accounts/register/`, `/accounts/login/` | Sign up and sign in |
| `/accounts/password-reset/` | Forgot password (Firebase sends the email) |
| `/accounts/firebase/session/` | Where the browser sends the Firebase token (not a page) |

## Project layout

```
learnspace/         (this repository)
  manage.py
  learnspace/
    settings.py     settings
    store.py        every read and write to Firestore
    seed.py         the six starter courses
  accounts/         Firebase sign-in: auth.py (sessions, request.user),
                    firebase.py (Firebase Admin SDK), views.py,
                    admin_panel.py (the /admin/ pages), make_admin command
  courses/          course pages, enrolment, progress, seed_firestore command,
                    teach.py (the teachers' /teach/ pages)
  contact/          contact form
  templates/        the HTML pages, made from the original files
  static/js/        the original scripts, plus firebase-auth.js
```

## Firebase

The Firebase project is **learningSpace** (project ID `learningspace-1f579`), on the
free Spark plan. It has:

- **Authentication** with Email/Password and Google sign-in turned on, and
  `localhost` and `127.0.0.1` as authorized domains. Add your real domain under
  Authentication > Settings > Authorized domains when the site goes online.
- **Cloud Firestore** in `asia-south1` (Mumbai), in production mode: browsers
  can't read or write it directly, only this server can, with the service
  account key.
- A web app, "LearnSpace web", whose settings are in `firebase-web-config.json`.

Put these two files next to `manage.py`:

- `firebase-web-config.json`: public settings for the sign-in pages.
- `firebase-service-account.json`: the secret key. Never share it or put it in
  git (it's already in `.gitignore`).

On a server you can use environment variables instead: `FIREBASE_WEB_CONFIG`
(the JSON text) and `FIREBASE_CREDENTIALS` (the path to the key file).

### What's stored in Firestore

| Collection | One document per | Fields |
| --- | --- | --- |
| `users` | student or teacher (ID = Firebase user ID) | email, first_name, last_name, interest, role (`student` or `teacher`; missing means student), teacher_approved (false while a new teacher waits; missing means approved), is_active, is_staff, created_at, last_login |
| `courses` | course (ID = its web address, e.g. `python-essentials`) | title, category (`development`, `design` or `data`), level, instructor, summary, description, hours, icon, card_background, card_text, is_published, is_featured, sort_order, modules (list of `{id, title, summary}`), owner_uid (the teacher who made it in the site) |
| `enrollments` | student + course (`<user ID>__<course>`) | user_key, user_email, course_slug, course_title, enrolled_at, completed_modules |
| `contact_messages` | message | name, email, subject, message, user_key, created_at, is_resolved |

Common jobs in the Firebase console (**Firestore Database > Data**):

- **Add or change a course:** edit or add a document in `courses`. Keep module
  `id`s unchanged once students have started, because progress refers to them.
- **Read contact messages:** open `contact_messages`; set `is_resolved` to true
  when handled.
- **Turn a student off:** set `is_active` to false on their `users` document.
  They're signed out on their next page load. (You can also disable them under
  Authentication > Users.)
- **Make someone an admin:** set `is_staff` to true on their `users` document.
  Admins can also edit any teacher's course from its page.
- **Change an account's type:** set `role` to `teacher` or `student` on their
  `users` document. New teachers wait until `teacher_approved` is true; the
  **People** admin page has an Approve button for this.

### How sign-in works

The browser signs in with Firebase, then sends the Firebase ID token to
Django. Django checks it with the Firebase Admin SDK, creates or updates the
student's document in `users`, and stores only their Firebase user ID in a
signed session cookie. Each page load reads their profile from Firestore.

## Live site (Vercel)

The site runs on Vercel at **https://learnspace-six.vercel.app** (project
`learnspace`). The GitHub repo is connected, so every push to `main` deploys
to production automatically. Vercel installs `requirements.txt`, runs
`collectstatic` and serves the static files itself (`vercel.json` marks the
project as Django). Its environment variables hold `DJANGO_SECRET_KEY`,
`FIREBASE_WEB_CONFIG` and `FIREBASE_SERVICE_ACCOUNT` (the key file's JSON), so
the key files are never uploaded. A new Vercel domain has to be added to the
authorized domains in Firebase Authentication before sign-in works there.

## Settings for a live server

| Variable | What it does |
| --- | --- |
| `DJANGO_SECRET_KEY` | A long random secret. Required on a live server: it signs the sign-in cookie. |
| `DJANGO_DEBUG` | Set to `false` on a live server. |
| `DJANGO_ALLOWED_HOSTS` | Your domain, e.g. `learnspace.example.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | e.g. `https://learnspace.example.com` |
| `DJANGO_EMAIL_BACKEND`, `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_EMAIL_USE_TLS`, `DJANGO_DEFAULT_FROM_EMAIL` | Mail server for contact notifications |
| `DJANGO_CONTACT_NOTIFY_EMAIL` | Where to send a copy of each contact message |
| `FIREBASE_WEB_CONFIG`, `FIREBASE_SERVICE_ACCOUNT` (key JSON) or `FIREBASE_CREDENTIALS` (key path) | Instead of the two Firebase files |

Before going live, also run `python manage.py collectstatic`, use a
production server such as gunicorn or waitress, and replace the Tailwind CDN
script in `templates/base.html` with a proper Tailwind build.

## Notes

- The Django versions of the original HTML pages live in `templates/`. The
  original static files are not part of this repository.
- The module titles and one-line summaries of the six starter courses were
  written as placeholders. Edit them in the Firebase console.
- Without the Firebase files the site still opens, but nobody can sign in and
  course data is only kept in memory.

## Troubleshooting

- **Sign-in or sign-up doesn't work, or the server stops with "The
  firebase-admin package isn't installed".** The server was started with the
  computer's own Python instead of the project's `.venv`. Start it with
  `.venv\Scripts\python manage.py runserver`. In VS Code, pick the `.venv`
  interpreter (Ctrl+Shift+P, "Python: Select Interpreter").
- **"Your sign-in could not be confirmed. Please try again."** Check the
  computer's clock first. The site accepts a clock up to five minutes slow,
  but no more ("Token used too early" in the server log). On
  Windows, open Settings > Time & language > Date & time and press
  **Sync now**.
- **`runserver` fails with `AttributeError: module 'accounts.models' has no
  attribute ...`** An old `migrations` folder from the SQLite version is still
  there. Delete the `migrations` folders in `accounts`, `courses` and
  `contact`; they are no longer used.
- **Courses page is empty.** Run `python manage.py seed_firestore`.
- **Data disappears when the server restarts.** The Firebase key file is
  missing, so the site is keeping data in memory. Put
  `firebase-service-account.json` next to `manage.py`.
