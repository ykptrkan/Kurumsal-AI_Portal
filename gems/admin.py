from django.contrib import admin
from django.utils.html import format_html, mark_safe
from .models import Gem

@admin.register(Gem)
class GemAdmin(admin.ModelAdmin):
    # Tablo görünümü yerine tek bir modern kart gösteriyoruz
    list_display = ('gem_card',)
    
    # Senin yazdığın filtreler ve arama çubuğu aynen kalıyor (llm_model_name güncellendi)
    list_filter = ('departments', 'is_active', 'api_provider', 'model_name')
    search_fields = ('name', 'description', 'system_prompt')
    
    # Çoklu seçimleri (Departmanlar ve yeni eklediğimiz Kişi Bazlı İzinler/Yasaklar) sağ-sol kutu arayüzüyle gösterir
    filter_horizontal = ('departments', 'allowed_users', 'blocked_users')

    # Düzenleme ekranını kategorilere bölerek Adminler için kullanımı kolaylaştırıyoruz
    fieldsets = (
        ('Genel Bilgiler', {
            'fields': ('name', 'description', 'icon', 'is_active')
        }),
        ('Yapay Zeka Ayarları', {
            # YENİ: api_provider ve model_name eklendi
            'fields': ('api_provider', 'model_name', 'system_prompt')
        }),
        ('Yetkilendirme & Erişim (Kurumsal Mantık)', {
            'fields': ('departments', 'allowed_users', 'blocked_users'),
            'description': mark_safe('<b>Kural 1:</b> Yasaklı kullanıcılar asla erişemez.<br><b>Kural 2:</b> Özel izinliler her durumda erişir.<br><b>Kural 3:</b> Diğer herkes departman yetkisine göre erişir.')
        }),
    )

    def gem_card(self, obj):
        # 1. Departmanları virgülle ayırıp değişkene atıyoruz
        departments = obj.departments.all()
        if departments.exists():
            dep_str = ", ".join([d.name for d in departments])
        else:
            dep_str = "Herkese Açık"

        # 2. İstisna Kullanıcı Sayıları (Özel İzinli ve Yasaklılar)
        allowed_count = obj.allowed_users.count()
        blocked_count = obj.blocked_users.count()

        # 3. Aktif/Pasif durumuna göre renk belirliyoruz
        status_color = "#10b981" if obj.is_active else "#ef4444" # Yeşil veya Kırmızı
        status_text = "Aktif" if obj.is_active else "Pasif"

        # 4. İkonu ve Açıklamayı güvenli şekilde çekiyoruz
        icon = getattr(obj, 'icon', 'fas fa-robot')
        description = getattr(obj, 'description', '') or 'Açıklama belirtilmemiş.'

        # 5. İstisna (Kişi bazlı) rozetleri dinamik oluşturuyoruz
        exceptions_html = ""
        if allowed_count > 0:
            exceptions_html += f'<span style="background: rgba(59, 130, 246, 0.1); color: #3b82f6; padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(59, 130, 246, 0.2);"><i class="fas fa-user-check" style="margin-right: 4px;"></i> +{allowed_count} Özel İzin</span> '
        if blocked_count > 0:
            exceptions_html += f'<span style="background: rgba(239, 68, 68, 0.1); color: #ef4444; padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(239, 68, 68, 0.2);"><i class="fas fa-user-slash" style="margin-right: 4px;"></i> -{blocked_count} Yasaklı</span>'

        # YENİ: Sağlayıcı Rengi
        provider_color = "#3b82f6" if obj.api_provider == 'openrouter' else "#10b981" if obj.api_provider == 'groq' else "#8b5cf6"
        
        # HTML Dizesi: (api_provider ve model_name rozeti eklendi)
        return format_html(
            '''
            <div style="background: #1e293b; border: 1px solid #334155; border-radius: 16px; padding: 20px; display: flex; align-items: center; gap: 20px; max-width: 900px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin: 10px 0; transition: transform 0.2s;">
                
                <div style="width: 65px; height: 65px; border-radius: 16px; background: rgba(56, 189, 248, 0.1); color: #38bdf8; display: flex; align-items: center; justify-content: center; font-size: 30px; flex-shrink: 0; border: 1px solid rgba(56, 189, 248, 0.2);">
                    <i class="{}"></i>
                </div>
                
                <div style="flex-grow: 1;">
                    <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 5px;">
                        <span style="color: #f8fafc; font-size: 18px; font-weight: bold;">{}</span>
                        <span style="background: {}; color: white; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: bold; letter-spacing: 0.5px;">{}</span>
                    </div>
                    
                    <div style="color: #94a3b8; font-size: 13.5px; line-height: 1.5; margin-bottom: 12px;">{}</div>
                    
                    <div style="display: flex; gap: 10px; font-size: 12px; flex-wrap: wrap;">
                        <span style="background: rgba(139, 92, 246, 0.1); color: {}; padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(139, 92, 246, 0.2);">
                            <i class="fas fa-plug" style="margin-right: 4px;"></i> {}
                        </span>
                        <span style="background: rgba(139, 92, 246, 0.1); color: #8b5cf6; padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(139, 92, 246, 0.2);">
                            <i class="fas fa-brain" style="margin-right: 4px;"></i> {}
                        </span>
                        <span style="background: rgba(16, 185, 129, 0.1); color: #10b981; padding: 5px 12px; border-radius: 8px; border: 1px solid rgba(16, 185, 129, 0.2);">
                            <i class="fas fa-users" style="margin-right: 4px;"></i> {}
                        </span>
                        {}
                    </div>
                </div>
                
                <div style="color: #38bdf8; font-size: 14px; font-weight: bold; background: rgba(56, 189, 248, 0.1); padding: 10px 18px; border-radius: 10px; border: 1px solid rgba(56, 189, 248, 0.2);">
                    Düzenle <i class="fas fa-pen" style="margin-left: 5px;"></i>
                </div>
            </div>
            ''',
            icon,
            obj.name,
            status_color, status_text,
            description[:90] + '...' if len(description) > 90 else description,
            provider_color, str(obj.api_provider).upper(), # Sağlayıcı ismi eklendi
            obj.model_name, # llm_model_name yerine model_name kullanıldı
            dep_str,
            mark_safe(exceptions_html)
        )
    gem_card.short_description = 'Yapay Zeka Asistanları'