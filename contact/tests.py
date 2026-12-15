from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage

DATA = {"name": "Hina", "email": "hina@example.com", "subject": "Question", "message": "When does the next cohort start?"}


class ContactTests(TestCase):
    def test_message_saved(self):
        resp = self.client.post(reverse("contact:contact"), DATA, follow=True)
        self.assertContains(resp, "Thank you, Hina!")
        self.assertEqual(ContactMessage.objects.get().subject, "Question")
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_email_rejected(self):
        resp = self.client.post(reverse("contact:contact"), {**DATA, "email": "not-an-email"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(ContactMessage.objects.exists())
        self.assertContains(resp, 'value="Hina"')

    @override_settings(CONTACT_NOTIFY_EMAIL="team@example.com")
    def test_notification_email_when_configured(self):
        self.client.post(reverse("contact:contact"), DATA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Question", mail.outbox[0].subject)
