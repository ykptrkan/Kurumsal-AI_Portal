# accounts/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html, mark_safe
from django.urls import reverse
from .models import CustomUser, Department

# DİĞER UYGULAMADAKİ MODELLERİ İÇE AKTARIYORUZ (İlişki Kurmak İçin)
from chats.models import ChatSession, ChatFile, Message

# ==========================================
# 1. KULLANICI İÇİN İLİŞKİSEL TABLOLAR (INLINES)
# ==========================================
class UserChatSessionInline(admin.TabularInline):
    """
    Kullanıcının içine girildiğinde, başlattığı sohbetleri
    doğrudan o sayfada bir tablo olarak listeler.
    """
    model = ChatSession
    extra = 0
    can_delete = False
    fields = ('session_number', 'title', 'gem', 'is_pinned', 'created_at', 'go_to_chat')
    readonly_fields = ('session_number', 'title', 'gem', 'is_pinned', 'created_at', 'go_to_chat')
    ordering = ('-created_at',)
    verbose_name = "Kullanıcının Sohbeti"
    verbose_name_plural = "KULLANICININ BAŞLATTIĞI SOHBETLER (ÖZET LİSTE)"

    def go_to_chat(self, obj):
        # Bu butona tıklayınca doğrudan o sohbetin detayına (içine) ışınlanırsın
        if obj.pk:
            url = reverse('admin:chats_chatsession_change', args=[obj.pk])
            return format_html('<a href="{}" style="background:#3b82f6; color:white; padding:6px 12px; border-radius:6px; text-decoration:none; font-weight:bold; font-size:11px;">Detaya Git ➔</a>', url)
        return "-"
    go_to_chat.short_description = "Direkt Erişim"

    def has_add_permission(self, request, obj=None):
        return False # Admin panelinden manuel sohbet eklemeyi kapat, sadece görüntüle

# ==========================================
# 2. DEPARTMAN YÖNETİMİ
# ==========================================
@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'user_count')
    search_fields = ('name',)

    def user_count(self, obj):
        count = obj.users.count()
        url = reverse("admin:accounts_customuser_changelist") + f"?department__id__exact={obj.id}"
        return format_html('<a href="{}" style="font-weight:bold; color:#3b82f6;">{} Kullanıcı Görüntüle</a>', url, count)
    user_count.short_description = "Bağlı Kullanıcılar"

# ==========================================
# 3. KULLANICI YÖNETİMİ (KONTROL MERKEZİ)
# ==========================================
@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    # Dış liste görünümü (YENİ SİSTEM: is_department_admin silindi, role eklendi)
    list_display = ('profile_card',)
    list_filter = ('department', 'role', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'email')

    # Kullanıcının içine girince sohbetleri (Inline) olarak aşağıda göster
    inlines = [UserChatSessionInline]

    # YENİ: Hantal HTML tabloları yerine Tıklanabilir Aksiyon Panosu
    readonly_fields = ('user_action_dashboard',)

    # Kullanıcının içine (Change Form) girildiğinde görünen alanları baştan tasarlıyoruz
    fieldsets = UserAdmin.fieldsets + (
        ('Kurumsal Bilgiler & Tercihler', {
            # YENİ SİSTEM: role, theme ve font alanları eklendi
            'fields': ('department', 'role', 'theme', 'font'),
        }),
        ('KULLANICI KONTROL MERKEZİ (İlişkili Veriler)', {
            'fields': ('user_action_dashboard',),
        }),
    )

    # --- TIKLANABİLİR AKSİYON PANOSU (SMART LINKS) ---
    def user_action_dashboard(self, obj):
        """ 
        Kullanıcının ilişkili olduğu tüm tablolara tek tıkla ve GÜVENLİ (Filtrelenmiş) 
        bir şekilde gidilmesini sağlayan devasa yönetim butonları.
        """
        if not obj.pk: return "Kullanıcıyı kaydettikten sonra istatistikler ve kısayollar görünecektir."

        # Veritabanından sayıları çekiyoruz
        chat_count = obj.chat_sessions.count() if hasattr(obj, 'chat_sessions') else 0
        file_count = ChatFile.objects.filter(session__user=obj).count()
        star_count = Message.objects.filter(session__user=obj, is_starred=True).count()

        # Admin URL'lerini oluştur ve kullanıcı ID'sine göre arama/filtreleme parametresi bağla
        chat_url = reverse("admin:chats_chatsession_changelist") + f"?user__id__exact={obj.id}"
        file_url = reverse("admin:chats_chatfile_changelist") + f"?session__user__id__exact={obj.id}"
        star_url = reverse("admin:chats_message_changelist") + f"?session__user__id__exact={obj.id}&is_starred__exact=1"

        return mark_safe(f'''
            <div style="display:flex; gap:20px; flex-wrap:wrap; margin-bottom:10px;">
                
                <a href="{chat_url}" style="flex:1; min-width:200px; background:#1e293b; border:1px solid #3b82f6; border-left: 5px solid #3b82f6; border-radius:10px; padding:20px; text-decoration:none; color:white; display:flex; align-items:center; justify-content:space-between; box-shadow:0 4px 6px rgba(0,0,0,0.1); transition: transform 0.2s;">
                    <div>
                        <div style="font-size:11px; color:#94a3b8; font-weight:bold; text-transform:uppercase; margin-bottom:5px; letter-spacing:1px;">Sohbet Oturumları</div>
                        <div style="font-size:28px; font-weight:900; color:#f8fafc;">{chat_count}</div>
                        <div style="font-size:11px; color:#3b82f6; margin-top:5px; font-weight:bold;">Tümünü Listele ➔</div>
                    </div>
                    <div style="font-size:35px; color:#3b82f6; opacity:0.8;"><i class="fas fa-comments"></i></div>
                </a>

                <a href="{file_url}" style="flex:1; min-width:200px; background:#1e293b; border:1px solid #10b981; border-left: 5px solid #10b981; border-radius:10px; padding:20px; text-decoration:none; color:white; display:flex; align-items:center; justify-content:space-between; box-shadow:0 4px 6px rgba(0,0,0,0.1); transition: transform 0.2s;">
                    <div>
                        <div style="font-size:11px; color:#94a3b8; font-weight:bold; text-transform:uppercase; margin-bottom:5px; letter-spacing:1px;">Yüklenen Dosyalar</div>
                        <div style="font-size:28px; font-weight:900; color:#f8fafc;">{file_count}</div>
                        <div style="font-size:11px; color:#10b981; margin-top:5px; font-weight:bold;">Tümünü Görüntüle ➔</div>
                    </div>
                    <div style="font-size:35px; color:#10b981; opacity:0.8;"><i class="fas fa-paperclip"></i></div>
                </a>

                <a href="{star_url}" style="flex:1; min-width:200px; background:#1e293b; border:1px solid #eab308; border-left: 5px solid #eab308; border-radius:10px; padding:20px; text-decoration:none; color:white; display:flex; align-items:center; justify-content:space-between; box-shadow:0 4px 6px rgba(0,0,0,0.1); transition: transform 0.2s;">
                    <div>
                        <div style="font-size:11px; color:#94a3b8; font-weight:bold; text-transform:uppercase; margin-bottom:5px; letter-spacing:1px;">Yıldızlı Mesajlar</div>
                        <div style="font-size:28px; font-weight:900; color:#f8fafc;">{star_count}</div>
                        <div style="font-size:11px; color:#eab308; margin-top:5px; font-weight:bold;">Tümünü İncele ➔</div>
                    </div>
                    <div style="font-size:35px; color:#eab308; opacity:0.8;"><i class="fas fa-star"></i></div>
                </a>
            </div>
            <p style="color:#64748b; font-size:12px; font-style:italic;">* Yukarıdaki panellere tıklayarak kullanıcının ilgili verilerine, Admin panelinin gelişmiş filtreleme ve arama özellikleriyle doğrudan erişebilirsiniz.</p>
        ''')
    user_action_dashboard.short_description = ""

    def profile_card(self, obj):
        dept_name = obj.department.name if getattr(obj, 'department', None) else "Departman Yok"
        badges = []
        
        # YENİ SİSTEM: 'role' kontrol edilerek rozetler atanıyor
        if getattr(obj, 'role', 'user') == 'admin':
            badges.append('<span style="background: rgba(239, 68, 68, 0.1); color: #ef4444; padding: 4px 10px; border-radius: 8px; font-size: 11px; font-weight: bold; border: 1px solid rgba(239, 68, 68, 0.2);">Sistem Yöneticisi</span>')
        elif getattr(obj, 'role', 'user') == 'developer':
            badges.append('<span style="background: rgba(245, 158, 11, 0.1); color: #f59e0b; padding: 4px 10px; border-radius: 8px; font-size: 11px; font-weight: bold; border: 1px solid rgba(245, 158, 11, 0.2);">Geliştirici (Onaya Tabi)</span>')
            
        badges_html = "".join(badges) if badges else '<span style="background: rgba(148, 163, 184, 0.1); color: #94a3b8; padding: 4px 10px; border-radius: 8px; font-size: 11px; font-weight: bold; border: 1px solid rgba(148, 163, 184, 0.2);">Standart Kullanıcı</span>'

        return format_html(
            '''
            <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 15px; display: flex; align-items: center; gap: 15px;">
                <div style="width: 50px; height: 50px; border-radius: 50%; background: #3b82f6; color: white; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: bold;">
                    {}
                </div>
                <div>
                    <div style="color: #f8fafc; font-size: 16px; font-weight: bold;">{} <span style="color:#94a3b8; font-size:12px; font-weight:normal;">({})</span></div>
                    <div style="color: #cbd5e1; font-size: 12px; margin-top:4px;"><i class="fas fa-building" style="color: #10b981;"></i> {}</div>
                    <div style="margin-top: 8px;">{}</div>
                </div>
            </div>
            ''',
            obj.username[0].upper(), obj.username, obj.email, dept_name, mark_safe(badges_html)
        )
    profile_card.short_description = 'Kullanıcı Kartı'