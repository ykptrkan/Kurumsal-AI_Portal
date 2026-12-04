from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from unittest.mock import patch
from .models import Message, ChatFile
from django.urls import reverse
from tempfile import TemporaryDirectory
from gems.models import Gem
from rag.document_service import document_service
from rag.models import QAPair
from .models import ChatSession
from .services.search_service import requires_web_search


class PortalFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="personel", password="test-password")
        self.gem = Gem.objects.create(name="Rehber", api_provider="local-demo")
        self.client.force_login(self.user)

    def session(self):
        return ChatSession.objects.create(user=self.user, gem=self.gem)

    def test_old_chat_links_remain_stable(self):
        first, second = self.session(), self.session()
        first.delete()
        url = reverse("chats:chat_room_with_id", args=[self.user.username, second.session_number])
        self.assertEqual(self.client.get(url).status_code, 200)
        second.delete()
        self.assertEqual(self.session().session_number, 3)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_revoked_access(self):
        session = self.session()
        self.gem.blocked_users.add(self.user)
        response = self.client.post(reverse("chats:ajax_send_message", args=[session.pk]), {"message": "Merhaba"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(session.messages.exists())

    def test_demo_qa_and_file(self):
        session = self.session()
        url = reverse("chats:ajax_send_message", args=[session.pk])
        QAPair.objects.create(gem=self.gem, question="Destek talebi", answer="Destek menüsü", source_file_name="Rehber")
        self.assertContains(self.client.post(url, {"message": "Destek talebi"}), "Destek menüsü")
        with TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            document = SimpleUploadedFile("plan.txt", "Toplantı günü cuma.".encode())
            result = self.client.post(url, {"message": "Toplantı günü?", "file": document})
            self.assertContains(result, "Toplantı günü cuma.")
            self.assertIn("plan.txt", session.messages.get(pk=result["X-Message-ID"]).content)

    def test_internal_question_stays_local(self):
        self.assertFalse(requires_web_search("Kurum politikası nedir?"))
        self.assertTrue(requires_web_search("Bugünkü hava durumu"))

    def test_no_duplicate_trailing_document_chunk(self):
        self.assertEqual(document_service.split_text("abcdef", 6, 2), ["abcdef"])
        self.assertEqual(document_service.split_text("abcdefgh", 6, 2), ["abcdef", "efgh"])

    def test_management_superuser_can_open_backoffice(self):
        admin = get_user_model().objects.create_superuser(username="yonetici", password="local-test")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/admin/", follow=True).status_code, 200)
        self.assertEqual(admin.role, "admin")

    def test_model_identity_uses_selected_model(self):
        self.gem.api_provider = "ollama"
        self.gem.model_name = "qwen2.5:7b"
        self.gem.save()
        session = self.session()
        response = self.client.post(reverse("chats:ajax_send_message", args=[session.pk]), {"message": "Hangi modelsin?"})
        self.assertContains(response, "qwen2.5:7b")
        self.assertEqual(session.messages.get(pk=response["X-Message-ID"]).content, response.content.decode())


class ConversationContextTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="context-user")
        self.gem = Gem.objects.create(name="Local", api_provider="ollama", model_name="qwen2.5:7b")
        self.session = ChatSession.objects.create(user=self.user, gem=self.gem)
        self.url = reverse("chats:ajax_send_message", args=[self.session.pk])
        self.client.force_login(self.user)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        override = self.settings(MEDIA_ROOT=directory.name)
        override.enable()
        self.addCleanup(override.disable)

    def test_date_comes_from_server(self):
        with patch("chats.views.ajax_views.AIProviderGateway") as gateway:
            result = self.client.post(self.url, {"message": "bugunun tarihi nedir"})
        self.assertContains(result, timezone.localdate().strftime("%d.%m.%Y"))
        gateway.assert_not_called()

    @patch("chats.views.ajax_views.rag_service.search", return_value=[])
    @patch("chats.views.ajax_views.AIProviderGateway.generate_response_stream", return_value=(part for part in ["Yanıt"]))
    def test_old_images_do_not_follow_unrelated_question(self, generate, search):
        ChatFile.objects.create(session=self.session, file_type="png", file_name="old.png",
                                file=SimpleUploadedFile("old.png", b"image"), content_summary="GÖRSEL payload")
        result = self.client.post(self.url, {"message": "hangi yazilim dillerini biliyorsun"})
        b''.join(result.streaming_content)
        self.assertEqual(generate.call_args.kwargs['image_list'], [])
        self.assertEqual(generate.call_args.args[0], "hangi yazilim dillerini biliyorsun")

    @patch("chats.views.ajax_views.AIProviderGateway.supports_images", return_value=False)
    def test_text_model_rejects_image_without_saving_message(self, supports):
        result = self.client.post(self.url, {"file": SimpleUploadedFile("image.png", b"image")})
        self.assertEqual(result.status_code, 400)
        self.assertFalse(self.session.messages.exists())
        self.assertFalse(self.session.files.exists())

    @patch("chats.views.ajax_views.rag_service.search", return_value=[])
    @patch("chats.views.ajax_views.AIProviderGateway.generate_response_stream")
    def test_explicit_reset_excludes_old_history_and_files_on_later_turns(self, generate, search):
        Message.objects.create(session=self.session, sender='user', content='OLD QUESTION')
        Message.objects.create(session=self.session, sender='ai', content='OLD ANSWER')
        ChatFile.objects.create(session=self.session, file_type='txt', content_summary='OLD DOCUMENT')
        for question in ['oncekileri unut su gorevi gerceklestir: kisa bir aciklama yaz', 'Biraz kısalt']:
            generate.return_value = (part for part in ['Yeni yanıt'])
            response = self.client.post(self.url, {'message': question})
            b''.join(response.streaming_content)
            prompt, history = generate.call_args.args
            self.assertNotIn('OLD', prompt + str(history))
        self.assertEqual(len(generate.call_args.args[1]), 2)

    @patch("chats.views.ajax_views.rag_service.search", return_value=[])
    @patch("chats.views.ajax_views.AIProviderGateway.generate_response_stream", return_value=(part for part in ['Görsel yanıtı']))
    @patch("chats.views.ajax_views.AIProviderGateway.supports_images", return_value=True)
    def test_supported_image_is_sent_without_fake_text_summary(self, supports, generate, search):
        response = self.client.post(self.url, {'message': 'Bu görseli açıkla', 'file': SimpleUploadedFile('picture.png', b'image')})
        self.assertEqual(response.status_code, 200)
        b''.join(response.streaming_content)
        self.assertEqual(len(generate.call_args.kwargs['image_list']), 1)
        self.assertEqual(self.session.files.get().content_summary, '')
        self.assertNotIn('hiyerarşik kurallara uygun adım adım', generate.call_args.args[0])
