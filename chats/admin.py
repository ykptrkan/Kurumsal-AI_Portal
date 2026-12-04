# chats/admin.py
from django.contrib import admin
from django.utils.html import format_html, mark_safe
from django.db.models import Count  # Klasör içindeki chat sayısını bulmak için
from .models import ChatSession, Message, ChatFile

# ==========================================
# GÖRÜNÜM İÇİ (INLINE) AYARLARI
# ==========================================
class MessageInline(admin.TabularInline):
    """ Bir sohbetin içine girildiğinde mesajları akordeon içinde gösterir """
    model = Message
    extra = 0
    # YENİ: 'is_starred' (Yıldız durumu) alanı eklendi
    readonly_fields = ('sender', 'is_starred', 'content', 'tokens_used', 'created_at') 
    can_delete = False
    classes = ['collapse']

class ChatFileInline(admin.TabularInline):
    """ Bir sohbetin içine girildiğinde yüklenen dosyaları listeler """
    model = ChatFile
    extra = 0
    readonly_fields = ('file_name', 'file_type', 'content_summary', 'uploaded_at')

# ==========================================
# 1. SOHBETLER (CHAT SESSION) - SOSYAL MEDYA AKIŞI & HİYERARŞİK KLASÖR
# ==========================================
@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    # Klasör görünümü için şablon tanımlaması
    change_list_template = "admin/chats/chatsession/folder_list.html"

    # YENİ: 'is_pinned' alanı tablo görünümüne eklendi
    list_display = ('social_feed_card', 'is_pinned', 'get_department', 'user', 'session_number')
    
    # Sadece kartın görünmesini istiyoruz, diğer sütunları UI'da gizleyelim
    list_display_links = ('social_feed_card',)
    
    # YENİ: Sabitlenme durumuna göre filtreleme eklendi
    list_filter = ('is_pinned', 'user__department', 'user', 'gem', 'created_at')
    
    # Arama çubuğu (Departman adına, kullanıcıya veya başlığa göre)
    search_fields = ('title', 'user__username', 'user__department__name')
    
    # YENİ: Önce sabitlenen sohbetler (-is_pinned), sonra en günceller (-updated_at) listelensin
    ordering = ('-is_pinned', '-updated_at')
    
    inlines = [ChatFileInline, MessageInline] 
    readonly_fields = ('created_at', 'updated_at', 'session_number')

    # ==========================================
    # HİYERARŞİK KLASÖR MANTIĞI YÖNETİCİSİ
    # ==========================================
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        
        # URL'deki filtre parametrelerini analiz et
        is_searching = bool(request.GET.get('q'))
        dept_id = request.GET.get('user__department__id__exact')
        user_id = request.GET.get('user__id__exact')
        is_no_dept = request.GET.get('user__department__isnull') == 'True'
        
        # 3. SEVİYE: SOHBET OTURUMLARI TABLOSU (Arama yapılıyorsa veya Kullanıcı klasörüne girilmişse)
        if is_searching or user_id:
            extra_context['folder_view_mode'] = 'sessions'
            if user_id and not is_searching:
                # Üst Klasöre Dön butonu için link hazırla
                if dept_id:
                    extra_context['back_link'] = f"?user__department__id__exact={dept_id}"
                elif is_no_dept:
                    extra_context['back_link'] = "?user__department__isnull=True"
                else:
                    extra_context['back_link'] = "?"
                    
        # 2. SEVİYE: KULLANICI KLASÖRLERİ (Bir departmanın içine girilmişse)
        elif dept_id or is_no_dept:
            extra_context['folder_view_mode'] = 'users'
            extra_context['back_link'] = "?" # Kök dizine (Tüm Departmanlara) dön
            
            if is_no_dept:
                extra_context['current_path'] = "Bireysel Kullanıcılar"
                qs = ChatSession.objects.filter(user__department__isnull=True)
            else:
                sample = ChatSession.objects.filter(user__department__id=dept_id).first()
                dept_name = sample.user.department.name if sample and sample.user.department else "Departman"
                extra_context['current_path'] = f"{dept_name} > Kullanıcılar"
                qs = ChatSession.objects.filter(user__department__id=dept_id)
                
            users = qs.values('user__id', 'user__username').annotate(chat_count=Count('id')).order_by('user__username')
            
            folders = []
            for u in users:
                link = f"?user__id__exact={u['user__id']}"
                if dept_id: link += f"&user__department__id__exact={dept_id}"
                if is_no_dept: link += "&user__department__isnull=True"
                
                folders.append({
                    'id': u['user__id'],
                    'name': u['user__username'] if u['user__username'] else "Sistem",
                    'count': u['chat_count'],
                    'link': link,
                    'icon': 'fa-user'
                })
            extra_context['folders'] = folders
            
        # 1. SEVİYE: KÖK DİZİN / DEPARTMAN KLASÖRLERİ (İlk açılış)
        else:
            extra_context['folder_view_mode'] = 'departments'
            extra_context['current_path'] = "Tüm Departmanlar"
            
            depts = ChatSession.objects.exclude(user__department__isnull=True).values(
                'user__department__id', 'user__department__name'
            ).annotate(chat_count=Count('id')).order_by('user__department__name')
            
            folders = []
            for d in depts:
                folders.append({
                    'id': d['user__department__id'],
                    'name': d['user__department__name'],
                    'count': d['chat_count'],
                    'link': f"?user__department__id__exact={d['user__department__id']}",
                    'icon': 'fa-building'
                })
                
            no_dept_count = ChatSession.objects.filter(user__department__isnull=True).count()
            if no_dept_count > 0:
                folders.append({
                    'id': 'none',
                    'name': 'Bireysel Kullanıcılar (Departmansız)',
                    'count': no_dept_count,
                    'link': "?user__department__isnull=True",
                    'icon': 'fa-users'
                })
            extra_context['folders'] = folders

        return super().changelist_view(request, extra_context=extra_context)
    
    # Hiyerarşi için özel metodlar
    def get_department(self, obj):
        return obj.user.department.name if obj.user.department else "Departman Yok"
    get_department.short_description = "Departman"
    get_department.admin_order_field = 'user__department'
    
    def social_feed_card(self, obj):
        user_initial = obj.user.username[0].upper() if obj.user else "U"
        username = obj.user.username if obj.user else "Sistem"
        time_str = obj.created_at.strftime("%d %b %Y, %H:%M")
        gem_name = obj.gem.name if obj.gem else "Genel Asistan"
        department_name = obj.user.department.name if obj.user.department else "Bireysel Kullanıcı"
        
        # YENİ: Sabitlenmiş Sohbetler için Özel Stil (Mavi Çerçeve ve İğne İkonu)
        card_border = "border: 2px solid #3b82f6; box-shadow: 0 0 15px rgba(59, 130, 246, 0.15);" if obj.is_pinned else "border: 1px solid #334155;"
        pin_badge = '<i class="fas fa-thumbtack" style="color:#3b82f6; margin-left:10px; transform: rotate(-45deg);" title="Sabitlenmiş Sohbet"></i>' if obj.is_pinned else ''
        
        # Dosya sayısını say ve rozet oluştur
        file_count = obj.files.count() if hasattr(obj, 'files') else 0
        file_badge = f'<span style="background:rgba(244, 63, 94, 0.1); color:#f43f5e; padding:4px 10px; border-radius:12px; font-size:12px; font-weight:bold; margin-left:15px;"><i class="fas fa-paperclip"></i> {file_count} Dosya</span>' if file_count > 0 else ''
        
        return format_html(
            '''
            <div style="background-color: #1e293b; {}; border-radius: 16px; padding: 20px; margin: 10px 0; width: 100%; max-width: 800px; transition: transform 0.2s;">
                <div style="display: flex; align-items: center; margin-bottom: 15px;">
                    <div style="width: 48px; height: 48px; border-radius: 50%; background: linear-gradient(135deg, #8b5cf6, #3b82f6); color: white; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: bold; margin-right: 15px; box-shadow: 0 4px 10px rgba(139, 92, 246, 0.3);">
                        {}
                    </div>
                    <div style="flex-grow: 1;">
                        <div style="font-weight: bold; font-size: 16px; color: #f8fafc;">{} <span style="font-size: 11px; font-weight: normal; color: #94a3b8; padding-left: 5px;">- {} (Sohbet No: {})</span> {}</div>
                        <div style="font-size: 12px; color: #94a3b8;">{}</div>
                    </div>
                    <div style="background: rgba(56, 189, 248, 0.1); color: #38bdf8; padding: 6px 14px; border-radius: 20px; font-size: 12px; font-weight: 600; border: 1px solid rgba(56, 189, 248, 0.2);">
                        <i class="fas fa-robot"></i> {}
                    </div>
                </div>
                
                <div style="margin: 0 0 20px 0; color: #e2e8f0; font-size: 17px; font-weight: 500; line-height: 1.5;">
                    "{}"
                </div>
                
                <div style="display: flex; align-items: center; border-top: 1px solid #334155; padding-top: 15px;">
                    <span style="color: #8b5cf6; font-size: 14px; font-weight: bold;">
                        <i class="fas fa-comment-dots"></i> Detayları Gör
                    </span>
                    {}
                </div>
            </div>
            ''',
            mark_safe(card_border), user_initial, username, department_name, obj.session_number, mark_safe(pin_badge), time_str, gem_name, obj.title, mark_safe(file_badge)
        )
    social_feed_card.short_description = 'Sosyal Medya Akışı (Sohbetler)'

# ==========================================
# 2. MESAJLAR - SOHBET BALONCUĞU (CHAT BUBBLE) TASARIMI
# ==========================================
@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    # YENİ: Yıldızlama durumu tabloya ve filtrelere eklendi
    list_display = ('chat_bubble_view', 'is_starred', 'session', 'created_at')
    search_fields = ('content', 'session__title', 'session__user__username')
    list_filter = ('is_starred', 'sender', 'created_at')

    # YENİ: Çapraz tablo filtrelemesine (Kullanıcı Profilinden Geliş) izin veriyoruz!
    def lookup_allowed(self, lookup, value):
        if lookup.startswith('session__user__id'):
            return True
        return super().lookup_allowed(lookup, value)
    
    def chat_bubble_view(self, obj):
        is_ai = obj.sender == 'ai' or obj.sender == 'system'
        bg_color = "#334155" if is_ai else "#3b82f6"
        align = "flex-start" if is_ai else "flex-end"
        icon = "fas fa-robot" if is_ai else "fas fa-user"
        
        # YENİ: Yıldızlı Mesajlar için Altın Sarısı Parlama Efekti
        star_glow = "border: 2px solid #eab308; box-shadow: 0 0 10px rgba(234, 179, 8, 0.2);" if obj.is_starred else "border: 1px solid transparent;"
        star_icon = mark_safe('<i class="fas fa-star" style="color:#eab308; position:absolute; top:-8px; right:-8px; font-size:18px;"></i>') if obj.is_starred else ""
        
        return format_html(
            '''
            <div style="display: flex; justify-content: {}; width: 100%; max-width: 800px; margin: 10px 0;">
                <div style="background: {}; padding: 15px 20px; border-radius: 16px; color: white; max-width: 80%; position: relative; {}">
                    {}
                    <div style="font-size: 10px; opacity: 0.7; margin-bottom: 5px; display: flex; gap: 5px; align-items: center;">
                        <i class="{}"></i> {}
                    </div>
                    <div style="font-size: 14px; line-height: 1.5;">{}</div>
                </div>
            </div>
            ''',
            align, bg_color, mark_safe(star_glow), star_icon, icon, 
            "Asistan" if is_ai else "Kullanıcı", 
            obj.content[:300] + '...' if len(obj.content) > 300 else obj.content
        )
    chat_bubble_view.short_description = 'Mesajlar Akışı'

# ==========================================
# 3. YÜKLENEN DOSYALAR - DOSYA KARTLARI
# ==========================================
@admin.register(ChatFile)
class ChatFileAdmin(admin.ModelAdmin):
    list_display = ('file_card',)
    list_filter = ('file_type', 'uploaded_at')
    search_fields = ('file_name', 'session__title', 'session__user__username')
    readonly_fields = ('uploaded_at',)

    # YENİ: Çapraz tablo filtrelemesine (Kullanıcı Profilinden Geliş) izin veriyoruz!
    def lookup_allowed(self, lookup, value):
        if lookup.startswith('session__user__id'):
            return True
        return super().lookup_allowed(lookup, value)

    def file_card(self, obj):
        icons = {
            'pdf': ('fas fa-file-pdf', '#ef4444'),
            'csv': ('fas fa-file-csv', '#10b981'),
            'xlsx': ('fas fa-file-excel', '#10b981'),
            'xls': ('fas fa-file-excel', '#10b981'),
            'doc': ('fas fa-file-word', '#3b82f6'),
            'docx': ('fas fa-file-word', '#3b82f6'),
        }
        icon_class, icon_color = icons.get(obj.file_type.lower(), ('fas fa-file-lines', '#94a3b8'))

        return format_html(
            '''
            <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 12px 15px; display: flex; align-items: center; gap: 15px; max-width: 500px;">
                <div style="color: {}; font-size: 24px;">
                    <i class="{}"></i>
                </div>
                <div style="flex-grow: 1; min-width: 0;">
                    <div style="color: #f8fafc; font-size: 14px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{}</div>
                    <div style="color: #94a3b8; font-size: 11px;">{} | {}</div>
                </div>
            </div>
            ''',
            icon_color, icon_class, obj.file_name, obj.file_type.upper(), obj.uploaded_at.strftime("%d %b %Y, %H:%M")
        )
    file_card.short_description = 'Dosya Bilgisi'