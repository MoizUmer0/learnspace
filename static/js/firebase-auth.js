// Firebase sign-in for LearnSpace.
//
// The browser signs in with Firebase, then sends the Firebase ID token to
// Django, which checks it and starts the normal site session. Firebase keeps
// nothing in the browser afterwards (in-memory persistence), so signing out
// of the site signs the person out everywhere.
const root = document.getElementById('firebase-settings');
const settings = JSON.parse(document.getElementById('firebase-config').textContent);
const sdk = 'https://www.gstatic.com/firebasejs/' + root.dataset.sdkVersion;
const loading = window.LearnSpaceLoading;
const authButtons = document.querySelectorAll('form[data-firebase-form] [type="submit"], [data-firebase-google]');

// The Firebase scripts take a moment to download. Until they're ready the
// buttons show "Loading" so nobody presses them too early.
authButtons.forEach(function (b) { if (loading) loading.buttonBusy(b, true, 'Loading…'); });
function buttonsReady() {
  authButtons.forEach(function (b) { if (loading) loading.buttonBusy(b, false); });
}

let firebaseApp, firebaseAuth;
try {
  firebaseApp = await import(sdk + '/firebase-app.js');
  firebaseAuth = await import(sdk + '/firebase-auth.js');
} catch (error) {
  buttonsReady();
  document.querySelectorAll('[data-firebase-error]').forEach(function (box) {
    box.textContent = "We couldn't load the sign-in service. Check your connection and refresh the page.";
    box.hidden = false;
  });
  throw error;
}
const { initializeApp } = firebaseApp;
const {
  getAuth,
  setPersistence,
  inMemoryPersistence,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  updateProfile,
  sendEmailVerification,
  sendPasswordResetEmail,
  GoogleAuthProvider,
  signInWithPopup,
  signOut,
} = firebaseAuth;

const app = initializeApp(settings);
const auth = getAuth(app);
await setPersistence(auth, inMemoryPersistence);
buttonsReady();

const MESSAGES = {
  'auth/invalid-credential': "That email and password don't match an account.",
  'auth/wrong-password': "That email and password don't match an account.",
  'auth/user-not-found': "That email and password don't match an account.",
  'auth/invalid-email': 'Please enter a valid email address.',
  'auth/email-already-in-use': 'An account with this email already exists. Try signing in.',
  'auth/weak-password': 'Please choose a stronger password (at least 6 characters).',
  'auth/too-many-requests': 'Too many attempts. Please wait a moment and try again.',
  'auth/popup-closed-by-user': 'The Google window was closed before signing in finished.',
  'auth/popup-blocked': 'Your browser blocked the Google window. Please allow pop-ups and try again.',
  'auth/network-request-failed': "We couldn't reach the sign-in service. Check your connection and try again.",
  'auth/user-disabled': 'This account has been turned off. Please contact us.',
};

function showError(form, text) {
  const box = form.querySelector('[data-firebase-error]');
  if (box) {
    box.textContent = text;
    box.hidden = false;
    box.focus();
  } else {
    alert(text);
  }
}

function clearError(form) {
  const box = form.querySelector('[data-firebase-error]');
  if (box) box.hidden = true;
}

const BUSY_TEXT = {
  login: 'Signing in…',
  register: 'Creating your account…',
  reset: 'Sending…',
};

// Spinner on the pressed button, the other buttons disabled, and the loading
// bar at the top of the page.
function setBusy(form, busy, button) {
  const card = form.closest('[data-firebase-card]') || form;
  const pressed = button || form.querySelector('[type="submit"]');
  card.querySelectorAll('button').forEach(function (b) {
    if (b !== pressed) b.disabled = busy;
  });
  if (loading) {
    loading.buttonBusy(pressed, busy, pressed && pressed.dataset.firebaseGoogle !== undefined
      ? 'Connecting to Google…'
      : BUSY_TEXT[form.dataset.firebaseForm]);
    if (busy) loading.start(); else loading.stop();
  } else if (pressed) {
    pressed.disabled = busy;
  }
  form.setAttribute('aria-busy', busy ? 'true' : 'false');
}

function messageFor(error) {
  return MESSAGES[error && error.code] || (error && error.message) || 'Something went wrong. Please try again.';
}

// Sends the Firebase token to Django and follows the redirect it returns.
async function startSession(form, user, extra) {
  const idToken = await user.getIdToken();
  const response = await fetch(root.dataset.sessionUrl, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': form.querySelector('[name=csrfmiddlewaretoken]').value,
    },
    body: JSON.stringify(Object.assign({ idToken: idToken, next: root.dataset.next || '' }, extra)),
  });
  const data = await response.json().catch(function () { return {}; });
  await signOut(auth); // Django's session is the one that counts from here on.
  if (!response.ok || !data.ok) {
    throw new Error(data.error || 'Your sign-in could not be confirmed. Please try again.');
  }
  window.location.assign(data.redirect);
}

function chosenRole(form) {
  const picked = form.querySelector('[name="role"]:checked');
  return picked ? picked.value : '';
}

function value(form, name) {
  const field = form.querySelector('[name="' + name + '"]');
  if (!field) return '';
  if (field.type === 'checkbox') return field.checked;
  return field.value.trim();
}

async function run(form, task, button) {
  clearError(form);
  setBusy(form, true, button);
  try {
    await task();
  } catch (error) {
    setBusy(form, false, button);
    showError(form, messageFor(error));
  }
}

// ---- Sign in ----
const loginForm = document.querySelector('form[data-firebase-form="login"]');
if (loginForm) {
  loginForm.addEventListener('submit', function (event) {
    event.preventDefault();
    run(loginForm, async function () {
      const cred = await signInWithEmailAndPassword(auth, value(loginForm, 'email'), loginForm.querySelector('[name="password"]').value);
      await startSession(loginForm, cred.user, {
        remember: value(loginForm, 'remember_me'),
        role: chosenRole(loginForm),
        admin: loginForm.dataset.admin === 'true',
      });
    });
  });
}

// ---- Sign up ----
const registerForm = document.querySelector('form[data-firebase-form="register"]');
if (registerForm) {
  registerForm.addEventListener('submit', function (event) {
    event.preventDefault();
    const password = registerForm.querySelector('[name="password"]').value;
    const confirm = registerForm.querySelector('[name="confirm_password"]').value;
    if (password !== confirm) {
      showError(registerForm, "The two passwords don't match.");
      return;
    }
    if (!value(registerForm, 'accept_terms')) {
      showError(registerForm, 'Please accept the terms to create your account.');
      return;
    }
    run(registerForm, async function () {
      const first = value(registerForm, 'first_name');
      const last = value(registerForm, 'last_name');
      const cred = await createUserWithEmailAndPassword(auth, value(registerForm, 'email'), password);
      await updateProfile(cred.user, { displayName: (first + ' ' + last).trim() });
      try { await sendEmailVerification(cred.user); } catch (e) { /* not essential */ }
      await startSession(registerForm, cred.user, {
        firstName: first,
        lastName: last,
        interest: value(registerForm, 'interest'),
        role: chosenRole(registerForm),
        remember: true,
      });
    });
  });
}

// ---- Continue with Google (on both pages) ----
document.querySelectorAll('[data-firebase-google]').forEach(function (button) {
  const form = button.closest('[data-firebase-card]').querySelector('form');
  button.addEventListener('click', function () {
    run(form, async function () {
      const cred = await signInWithPopup(auth, new GoogleAuthProvider());
      const extra = { remember: true, role: chosenRole(form), admin: form.dataset.admin === 'true' };
      if (form.dataset.firebaseForm === 'register') extra.interest = value(form, 'interest');
      if (form.dataset.firebaseForm === 'login') extra.remember = value(form, 'remember_me');
      await startSession(form, cred.user, extra);
    }, button);
  });
});

// ---- Forgot password ----
const resetForm = document.querySelector('form[data-firebase-form="reset"]');
if (resetForm) {
  resetForm.addEventListener('submit', function (event) {
    event.preventDefault();
    run(resetForm, async function () {
      try {
        await sendPasswordResetEmail(auth, value(resetForm, 'email'));
      } catch (error) {
        // Don't reveal whether an account exists for this email.
        if (error.code !== 'auth/user-not-found') throw error;
      }
      resetForm.hidden = true;
      document.getElementById('reset-sent').hidden = false;
    });
  });
}
