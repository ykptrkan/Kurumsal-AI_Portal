from rag.models import QAPair
from .chat_utils import get_search_keywords, normalize_tr


def answer_from_sources(session, question):
    """Çevrimdışı demoda eşleşen metni ve kaynağını gösterir."""
    terms = set(get_search_keywords(question))
    candidates = []
    for attachment in session.files.exclude(content_summary=""):
        for line in attachment.content_summary.splitlines():
            candidates.append((line, line, attachment.file_name))
    for qa in QAPair.objects.filter(gem=session.gem):
        candidates.append((qa.question + " " + qa.answer, qa.answer, qa.source_file_name))
    best_score = 0
    answer = "Örnek kaynaklarda eşleşme bulunamadı. «Destek talebi nasıl açılır?» sorusunu deneyin."
    for searchable, excerpt, source in candidates:
        words = normalize_tr(searchable).split()
        score = sum(any(word.startswith(term) for word in words) for term in terms)
        if score > best_score:
            best_score = score
            answer = f"{excerpt}\n\nKaynak: {source or 'Örnek bilgi bankası'}"
    return answer
