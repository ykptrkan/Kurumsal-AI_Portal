"""Geçici veritabanıyla giriş, sohbet ve yönetim ekranlarını iki boyutta sınar."""
import asyncio
import os
import sys
import tempfile
import threading
import json
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import make_server, WSGIServer

from playwright.sync_api import sync_playwright


class Server(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def check(directory):
    os.environ.update(DJANGO_SETTINGS_MODULE="ai_portal.settings", DJANGO_SECRET_KEY="ui-test",
                      PORTAL_DATA=directory, PORTAL_DEMO="1")
    import django
    django.setup()
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.wsgi import get_wsgi_application
    from gems.models import Gem
    from rag.models import QAPair
    call_command("migrate", verbosity=0)
    admin = get_user_model().objects.create_superuser("ui", password="ui-local-test")
    gem = Gem.objects.create(name="Kurum Rehberi", api_provider="local-demo", model_name="metin-arama")
    QAPair.objects.create(gem=gem, question="Destek talebi", answer="Destek menüsünü açın.", source_file_name="Rehber")
    from accounts.models import Department
    from config_manager.models import Theme, Font
    from backoffice.models import ShadowRequest, SystemLog, ErrorLog, Notification, BulkImportTask
    from django.contrib.contenttypes.models import ContentType
    from django.core.files.base import ContentFile
    from bookcase.models import UserFile
    from support.models import Ticket
    from rag.models import Document
    from chats.models import PromptTemplate
    developer = get_user_model().objects.create_user('developer', password='ui-local-test', role='developer')
    from django.contrib.auth.models import Permission
    developer.user_permissions.add(Permission.objects.get(content_type__app_label='support', codename='view_ticket'))
    Department.objects.create(name='Kontrol Departmanı')
    Theme.objects.get_or_create(code='audit-dark', defaults={'name': 'Kontrol Teması', 'css_filename': 'dark.css'})
    Font.objects.create(name='Kontrol Fontu', font_family='Inter', font_filename='Inter_18pt-Regular.ttf')
    PromptTemplate.objects.create(title='Kontrol Şablonu', content='Destek talebi')
    UserFile.objects.create(user=admin, file=ContentFile(b'Friday meeting', name='note.txt'))
    Document.objects.create(gem=gem, original_filename='source.txt', file_type='txt', file=ContentFile(b'Support', name='source.txt'))
    Ticket.objects.create(user=admin, subject='Kontrol talebi', message='Kontrol açıklaması')
    Notification.objects.create(user=admin, title='Kontrol bildirimi', message='Ayrıntı')
    ShadowRequest.objects.create(developer=admin, action='CREATE', content_type=ContentType.objects.get_for_model(Department),
                                 data={'name': 'Onay bekleyen departman', 'summary_text': 'Kontrol talebi'})
    SystemLog.objects.create(action_type='AUTO', target_table='gem', summary='Kontrol kaydı', payload_data={'name': 'Örnek'})
    ErrorLog.objects.create(error_code='Kontrol', error_message='Örnek hata', path='/kontrol/')
    BulkImportTask.objects.create(uploaded_by=admin, target_model='department', file=ContentFile(b'[]', name='empty.json'))
    http = make_server("127.0.0.1", 0, StaticFilesHandler(get_wsgi_application()), server_class=Server)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge" if sys.platform == "win32" else None)
            for width, height in [(1360, 850), (390, 844)]:
                page = browser.new_page(viewport={"width": width, "height": height})
                url = f"http://127.0.0.1:{http.server_port}"
                external_requests = []
                page.on("request", lambda req: external_requests.append(req.url)
                        if req.url.startswith(('http://', 'https://')) and not req.url.startswith(url + '/') else None)
                page.goto(url + "/login/")
                if "--screenshots" in sys.argv and width > 1000:
                    page.screenshot(path="docs/giris.png")
                page.get_by_label("Kullanıcı adı", exact=True).fill("ui")
                page.locator("[name=password]").fill("ui-local-test")
                page.locator("form").first.locator("[type=submit]").click()
                page.locator("#start-assistant").select_option(str(gem.pk))
                assert page.locator('#start-mic-btn').count() == 0
                page.locator("#start-message").fill("Destek talebi")
                page.locator("#start-send-btn").click()
                page.get_by_text("Kaynak: Rehber", exact=False).last.wait_for(state="visible")
                page.get_by_title('Yıldızla', exact=True).last.click()
                page.get_by_title('Kurumsal Hafızaya Ekle', exact=True).last.click()
                page.locator('#toast-message').filter(has_text='hafızaya').wait_for(state='visible')
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if "--screenshots" in sys.argv and width > 1000:
                    page.screenshot(path="docs/kaynakli-sohbet.png")
                if width > 1000:
                    page.evaluate("toggleSidebar()")
                    page.goto(url + "/chat/starred/")
                    page.wait_for_url("**/chat/starred/")
                    assert page.locator("#sidebar").evaluate("el => el.offsetWidth") == 45
                assert page.goto(url + "/admin/").ok
                if "--audit" in sys.argv:
                    output = Path(".portal-data/ui-review")
                    output.mkdir(parents=True, exist_ok=True)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    for route in ["/chat/", "/chat/starred/", "/kitaplik/", "/profile/", "/guvenlik/cihazlar/",
                                  "/admin/", "/admin/users/", "/admin/gems/", "/admin/training-data/",
                                  "/admin/tickets/", "/admin/notifications/", "/admin/departments/", "/admin/permissions/",
                                  "/admin/review-requests/", "/admin/prompts/", "/admin/prompts/yeni/",
                                  "/admin/themes/", "/admin/themes/add/", "/admin/fonts/", "/admin/fonts/add/",
                                  "/admin/settings/general/", "/admin/imports/", "/admin/chats/", "/admin/library/",
                                  "/admin/system-logs/", "/admin/user-logs/", "/admin/system-errors/"]:
                        errors.clear()
                        response = page.goto(url + route)
                        page.wait_for_timeout(200)
                        assert response.ok, route
                        missing = page.evaluate(r"""() => {
                            const missing = [];
                            for (const el of document.querySelectorAll('[onclick],[onsubmit],[onchange],[oninput]')) {
                                for (const attr of ['onclick','onsubmit','onchange','oninput']) {
                                    const code = el.getAttribute(attr) || '';
                                    const match = code.match(/^\s*(?:return\s+)?([A-Za-z_$][\w$]*)\s*\(/);
                                    if (match && !['if','confirm','alert'].includes(match[1]) && typeof window[match[1]] !== 'function')
                                        missing.push(match[1]);
                                }
                            }
                            return [...new Set(missing)];
                        }""")
                        assert not missing, (route, missing)
                        if route == "/admin/system-logs/":
                            page.get_by_role('button', name='JSON Gör').first.click()
                            assert page.locator('#dataModal').is_visible()
                            page.keyboard.press('Escape')
                            assert not page.locator('#dataModal').is_visible()
                        if route == "/admin/gems/":
                            assert page.locator("#page-heading").inner_text() == "Asistanlar"
                            page.locator("#searchInput").fill("bulunmayan-asistan")
                            page.locator("#searchInput").press("End")
                            assert page.locator("#gem-search-empty").is_visible()
                            page.locator("#searchInput").fill("")
                            page.locator("#searchInput").press("End")
                            page.get_by_title("Düzenle", exact=True).first.click()
                            assert page.locator("#g_desc").input_value() == ""
                            assert page.locator("#g_api").input_value() == "local-demo"
                            page.get_by_role("button", name="İptal", exact=True).click()
                            page.get_by_role("button", name="Asistan Ekle", exact=True).click()
                            assert not page.locator("#customModelInput").evaluate("el => el.required")
                            page.get_by_role("button", name="İptal", exact=True).click()
                        if route == "/guvenlik/cihazlar/":
                            assert page.locator("#custom-confirm-modal").count() == 1
                            page.evaluate("triggerSessionTerminate('test', 'Örnek cihaz')")
                            page.get_by_text('Oturumu Sonlandır', exact=True).wait_for(state="visible")
                            page.get_by_role("button", name="İptal", exact=True).click()
                            page.locator("#custom-confirm-modal").wait_for(state="hidden")
                        name = route.strip("/").replace("/", "-") or "home"
                        page.screenshot(path=str(output / f"{width}-{name}.png"))
                        print(json.dumps({"width": width, "route": route, "status": response.status,
                                          "title": page.title(), "errors": errors,
                                          "overflow": page.evaluate("document.documentElement.scrollWidth > innerWidth")}), flush=True)
                        assert not errors, (route, errors)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), route
                    if width > 1000:
                        # Kaydet, doğrulama hatası, düzenle, sil ve onay: yalnız geçici veriler.
                        page.goto(url + '/admin/prompts/yeni/')
                        page.locator('[name=title]').fill('UI işlem şablonu')
                        page.locator('[name=content]').fill('Kısa bir özet yaz.')
                        page.locator('form [type=submit]').click()
                        page.wait_for_url('**/admin/prompts/')
                        row = page.locator('tr').filter(has_text='UI işlem şablonu')
                        row.get_by_title('Düzenle').click()
                        page.locator('[name=content]').fill('Güncellenmiş özet talebi.')
                        page.locator('form [type=submit]').click()
                        page.wait_for_url('**/admin/prompts/')
                        row = page.locator('tr').filter(has_text='UI işlem şablonu')
                        row.get_by_title('Sil', exact=True).click()
                        page.locator('#custom-confirm-cancel').click()
                        assert row.count() == 1
                        row.get_by_title('Sil', exact=True).click()
                        page.locator('#custom-confirm-ok').click()
                        row.wait_for(state='detached')
                        page.goto(url + '/admin/themes/add/')
                        page.locator('[name=name]').fill('Kaydedilecek tema')
                        page.locator('[name=code]').fill('audit-dark')
                        page.locator('[name=css_filename]').fill('dark.css')
                        page.locator('form [type=submit]').click()
                        page.locator('#toast-container').filter(has_text='zaten').wait_for(state='visible')
                        assert page.locator('[name=name]').input_value() == 'Kaydedilecek tema'
                        page.locator('[name=code]').fill('audit-created')
                        page.locator('form [type=submit]').click()
                        page.wait_for_url('**/admin/themes/')
                        row = page.locator('tr').filter(has_text='Kaydedilecek tema')
                        row.get_by_title('Sil', exact=True).click()
                        page.locator('#custom-confirm-ok').click()
                        row.wait_for(state='detached')
                        page.goto(url + '/admin/departments/')
                        page.get_by_role('button', name='Yeni Ekle', exact=True).click()
                        page.locator('#deptName').fill('UI işlem departmanı')
                        page.locator('#deptForm [type=submit]').click()
                        page.wait_for_url('**/admin/departments/')
                        page.get_by_text('UI işlem departmanı', exact=True).wait_for(state='visible')
                        row = page.locator('tr').filter(has_text='UI işlem departmanı')
                        row.locator('button[onclick^="executeAjaxAction"]').click()
                        page.locator('#custom-confirm-ok').click()
                        row.wait_for(state='detached')
                        page.goto(url + '/admin/review-requests/')
                        page.locator('button[onclick*="APPROVE"]').first.click()
                        page.locator('#custom-confirm-ok').click()
                        page.locator('#toast-container').filter(has_text='Talep uygulandı').wait_for(state='visible')
                        page.goto(url + '/admin/departments/')
                        page.get_by_text('Onay bekleyen departman', exact=True).wait_for(state='visible')
                        page.goto(url + '/logout/')
                        page.goto(url + '/login/')
                        page.get_by_label('Kullanıcı adı', exact=True).fill('developer')
                        page.locator('[name=password]').fill('ui-local-test')
                        page.locator('form').first.locator('[type=submit]').click()
                        page.wait_for_url('**/chat/')
                        page.goto(url + '/admin/tickets/')
                        assert page.get_by_title('Sil', exact=True).count() == 0
                        page.get_by_role('button', name='İncele', exact=True).first.click()
                        assert page.locator('#ticketForm [type=submit]').count() == 0
                        assert page.locator('#s_new').is_disabled()
                        page.goto(url + '/logout/')
                        page.goto(url + '/login/')
                        page.get_by_label('Kullanıcı adı', exact=True).fill('ui')
                        page.locator('[name=password]').fill('ui-local-test')
                        page.locator('form').first.locator('[type=submit]').click()
                        page.wait_for_url('**/chat/')
                        print('CRUD UI OK: prompt, theme validation/save/delete, department, approval', flush=True)
                    page.goto(url + "/admin/")
                if width > 1000:
                    page.evaluate("toggleSidebar()")
                    page.reload()
                    assert page.locator("#sidebar").evaluate("el => el.offsetWidth") == 76
                    assert page.locator("#main-content").evaluate("el => el.offsetLeft") == 76
                assert not external_requests, "Arayüz dış HTTP isteği gönderdi"
                page.close()
                print("UI OK", width)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        check(directory)
