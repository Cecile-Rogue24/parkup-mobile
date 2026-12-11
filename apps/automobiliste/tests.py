from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class MobileAppTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="mobile-user",
            password="secure-password",
            role="automobiliste",
        )

    def test_mobile_shell_exposes_installable_app_metadata(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("auto:plan"))

        self.assertContains(response, 'rel="manifest"')
        self.assertContains(response, "service-worker.js")
        self.assertContains(response, "Plan des places")

    def test_service_worker_is_served_for_the_mobile_app_scope(self):
        response = self.client.get(reverse("auto:service_worker"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertEqual(response["Cache-Control"], "no-cache")
        self.assertIn(b"parkup-static-v1", b"".join(response.streaming_content))
