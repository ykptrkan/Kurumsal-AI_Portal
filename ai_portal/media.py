"""Yüklenen dosyaları veritabanındaki sahiplik ve asistan izinleriyle sunar."""
import re
from pathlib import Path

from django.conf import settings
from django.db.models import Q
from django.http import FileResponse, Http404

from bookcase.models import UserFile
from chats.models import ChatFile
from chats.services.chat_utils import get_allowed_gems_for_user
from config_manager.models import SiteConfig
from rag.models import Document, QAPair
from backoffice.models import BulkImportTask


def protected_media(request, path):
    root = Path(settings.MEDIA_ROOT).resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise Http404
    public = SiteConfig.objects.filter(Q(logo_image=path) | Q(favicon_image=path)).exists()
    allowed = public
    user = request.user
    if not public and user.is_authenticated and user.is_active:
        admin = user.is_superuser or user.role == "admin"
        chats = ChatFile.objects.filter(file=path)
        library = UserFile.objects.filter(file=path)
        imports = BulkImportTask.objects.filter(file=path)
        if not (admin or user.has_perm("chats.view_chatsession")):
            chats = chats.filter(session__user=user)
        if not (admin or user.has_perm("bookcase.view_userfile")):
            library = library.filter(user=user)
        if not admin:
            imports = imports.filter(uploaded_by=user)
        allowed = chats.exists() or library.exists() or imports.exists()
        documents = Document.objects.all()
        images = QAPair.objects.filter(image_path=path)
        if not (admin or user.has_perm("rag.view_document")):
            gems = get_allowed_gems_for_user(user)
            documents = documents.filter(gem__in=gems)
        if not (admin or user.has_perm("rag.view_qapair")):
            gems = get_allowed_gems_for_user(user)
            images = images.filter(gem__in=gems)
        allowed = allowed or documents.filter(file=path).exists() or images.exists()
        match = re.fullmatch(r"rag_images/doc_(\d+)_p\d+_i\d+\.[a-zA-Z0-9]+", path)
        if match:
            allowed = allowed or documents.filter(pk=match[1]).exists()
    if not allowed:
        raise Http404
    response = FileResponse(target.open("rb"), as_attachment=target.suffix.lower() not in
                            {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf"})
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    return response
