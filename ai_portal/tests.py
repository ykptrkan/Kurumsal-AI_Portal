from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, SimpleTestCase, override_settings

from bookcase.models import UserFile
from chats.services.search_service import extract_text_from_url, perform_web_search
from config_manager.models import SiteConfig
from gems.models import Gem
from llm_gateway.services import AIProviderGateway
from rag.models import Document


@override_settings(PORTAL_ALLOW_EXTERNAL_AI=False, PORTAL_ALLOW_WEB_ACCESS=False)
class OutboundPrivacyTests(SimpleTestCase):
    @patch("requests.sessions.Session.request")
    @patch("requests.get")
    def test_external_calls_are_blocked(self, get, post):
        for provider in ("openai", "groq", "gemini", "openrouter", "unknown"):
            gateway = AIProviderGateway(provider, "test", "")
            self.assertEqual(gateway.generate_response("private")['status'], 'error')
            self.assertIn("kapalı", ''.join(gateway.generate_response_stream("private")))
        with override_settings(OLLAMA_URL="https://external.example/v1/chat/completions"):
            self.assertEqual(AIProviderGateway("ollama", "test", "").generate_response("private")['status'], 'error')
        self.assertEqual(perform_web_search("private"), "")
        self.assertIn("kapalı", extract_text_from_url("https://example.com"))
        get.assert_not_called()
        post.assert_not_called()

    @patch("requests.sessions.Session.request")
    @patch.dict("os.environ", {"PORTAL_WORKSTATION": ""})
    def test_local_response_and_redirect_refusal(self, post):
        gateway = AIProviderGateway("ollama", "test", "")
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {"choices": [{"message": {"content": "yerel yanıt"}}]}
        self.assertEqual(gateway.generate_response("private")['content'], "yerel yanıt")
        self.assertFalse(post.call_args.kwargs['allow_redirects'])
        post.return_value.status_code = 302
        self.assertEqual(gateway.generate_response("private")['status'], 'error')


class MediaPrivacyTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.override = override_settings(MEDIA_ROOT=directory.name)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.root = Path(directory.name)
        self.owner = get_user_model().objects.create_user(username="owner")
        self.other = get_user_model().objects.create_user(username="other")
        self.file = UserFile.objects.create(user=self.owner, file=SimpleUploadedFile("private.txt", b"private"))

    def test_owner_only_and_no_public_indexes(self):
        self.assertEqual(self.client.get(self.file.file.url).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.file.file.url).status_code, 404)
        self.client.force_login(self.owner)
        response = self.client.get(self.file.file.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b"private")
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        (self.root / 'index.pkl').write_bytes(b'private index')
        self.assertEqual(self.client.get('/media/index.pkl').status_code, 404)

    def test_revoked_document_access(self):
        gem = Gem.objects.create(name="Restricted")
        doc = Document.objects.create(gem=gem, original_filename="source.txt",
                                      file=SimpleUploadedFile("source.txt", b"source"))
        self.client.force_login(self.owner)
        response = self.client.get(doc.file.url)
        self.assertEqual(response.status_code, 200)
        response.close()
        gem.blocked_users.add(self.owner)
        self.assertEqual(self.client.get(doc.file.url).status_code, 404)

    def test_public_branding_and_privacy_headers(self):
        config = SiteConfig.load()
        config.logo_image = SimpleUploadedFile("logo.svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>')
        config.save()
        response = self.client.get(config.logo_image.url)
        self.assertEqual(response.status_code, 200)
        response.close()
        page = self.client.get('/login/')
        self.assertIn("connect-src 'self'", page['Content-Security-Policy'])
        self.assertEqual(page['Referrer-Policy'], 'same-origin')
