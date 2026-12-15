import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import redirect, render

from learnspace.store import get_store, user_key

from .forms import ContactForm

logger = logging.getLogger(__name__)


def contact(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.get_full_name(), "email": request.user.email}
    form = ContactForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        msg = form.cleaned_data
        get_store().add_contact_message(
            {**msg, "user_key": user_key(request.user) if request.user.is_authenticated else None}
        )
        if settings.CONTACT_NOTIFY_EMAIL:
            try:
                send_mail(
                    f"[LearnSpace contact] {msg['subject']}",
                    f"From: {msg['name']} <{msg['email']}>\n\n{msg['message']}",
                    settings.DEFAULT_FROM_EMAIL,
                    [settings.CONTACT_NOTIFY_EMAIL],
                )
            except Exception:  # The message is saved either way.
                logger.exception("Could not send contact notification email")
        messages.success(request, f"Thank you, {msg['name']}! Your message has been sent. We'll reply by email.")
        return redirect("contact:contact")
    return render(request, "contact/contact.html", {"form": form})
