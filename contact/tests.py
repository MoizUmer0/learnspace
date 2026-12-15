from django.core import mail
from django.test import override_settings
from django.urls import reverse

from learnspace.testing import StoreTestCase

DATA = {"name": "Hina", "email": "hina@example.com", "subject": "Question", "message": "When does the next cohort start?"}


class ContactTests(StoreTestCase):
    def test_message_saved(self):
        resp = self.client.post(reverse("contact:contact"), DATA, follow=True)
        self.assertContains(resp, "Thank you, Hina!")
        [saved] = self.store.contact_messages.values()
        self.assertEqual(saved["subject"], "Question")
        self.assertFalse(saved["is_resolved"])
        self.assertIsNone(saved["user_key"])
        self.assertEqual(len(mail.outbox), 0)

    def test_invalid_email_rejected(self):
        resp = self.client.post(reverse("contact:contact"), {**DATA, "email": "not-an-email"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(self.store.contact_messages)
        self.assertContains(resp, 'value="Hina"')

    @override_settings(CONTACT_NOTIFY_EMAIL="team@example.com")
    def test_notification_email_when_configured(self):
        self.client.post(reverse("contact:contact"), DATA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Question", mail.outbox[0].subject)

    def test_signed_in_message_linked_to_student(self):
        self.sign_in("uid-7", "sara@example.com", "Sara")
        resp = self.client.get(reverse("contact:contact"))
        self.assertContains(resp, 'value="sara@example.com"')
        self.client.post(reverse("contact:contact"), DATA)
        [saved] = self.store.contact_messages.values()
        self.assertEqual(saved["user_key"], "uid-7")
