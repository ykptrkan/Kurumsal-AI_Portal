# chats/services/__init__.py

# ==========================================
# CHAT UTILS (Yardımcı Araçlar)
# ==========================================
from .chat_utils import (
    normalize_tr,
    get_search_keywords,
    get_allowed_gems_for_user
)

# ==========================================
# SEARCH SERVICE (Arama ve Veri Motorları)
# ==========================================
from .search_service import (
    extract_text_from_url,
    requires_web_search,
    perform_web_search
)