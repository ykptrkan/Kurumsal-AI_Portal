# chats/views/__init__.py

# ==========================================
# ANA SOHBET EKRANI (CORE)
# ==========================================
from .core_views import (
    chat_room_view, 
    create_new_chat
)

# ==========================================
# YAPAY ZEKA VE RAG MOTORU (AJAX)
# ==========================================
from .ajax_views import (
    ajax_send_message
)

# ==========================================
# HAFIZA VE SOHBET GEÇMİŞİ (MEMORY)
# ==========================================
from .memory_views import (
    add_to_memory,
    starred_messages_view,
    toggle_star_message
)

# ==========================================
# SOHBET AYARLARI (SETTINGS)
# ==========================================
from .settings_views import (
    delete_chat,
    update_gem,
    rename_chat,
    toggle_pin_chat,
    export_chat
)

# ==========================================
# SİSTEM HATA SAYFALARI (ERRORS)
# ==========================================
from .error_views import (
    custom_404_view,
    custom_403_view,
    custom_500_view
)