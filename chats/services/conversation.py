"""Sohbet bağlamını güncel istek ve açık sıfırlama sınırıyla hazırlar."""
import re
from django.utils.html import strip_tags
from .chat_utils import normalize_tr

IMAGE_EXTENSIONS = ('jpg', 'jpeg', 'png', 'webp', 'gif')


def requests_reset(text):
    return bool(re.search(r'\b(oncekileri unut|onceki mesajlari unut|gecmisi unut|'
                          r'onceki konusmayi unut|sohbeti sifirla)\b', normalize_tr(text)))


def references_image(text):
    return bool(re.search(r'\b(gorsel\w*|resim\w*|fotograf\w*|ekran goruntusu\w*)\b', normalize_tr(text)))


def context_boundary(session, current_message):
    for message in session.messages.filter(sender='user', pk__lte=current_message.pk).order_by('-pk').iterator():
        if requests_reset(message.content):
            return message
    return None


def build_history(session, current_message, boundary=None):
    messages = session.messages.filter(sender__in=('user', 'ai'), pk__lt=current_message.pk)
    if boundary:
        messages = messages.filter(pk__gte=boundary.pk)
    result = []
    budget = 6000
    for message in messages.order_by('-pk')[:10]:
        content = strip_tags(message.content).strip()
        if not content:
            continue
        content = content[:min(2000, budget)]
        result.append({'role': 'user' if message.sender == 'user' else 'assistant', 'content': content})
        budget -= len(content)
        if budget <= 0:
            break
    result.reverse()
    # Bağlamı ortasından keserken tek başına asistan cevabıyla başlamasın.
    while result and result[0]['role'] != 'user':
        result.pop(0)
    return result
