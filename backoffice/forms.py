# backoffice/forms.py
from django import forms
from config_manager.models import Theme, Font, SiteConfig

class ThemeForm(forms.ModelForm):
    class Meta:
        model = Theme
        fields = ['name', 'code', 'css_filename', 'icon', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent'}),
            'code': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: dark'}),
            'css_filename': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: dark.css'}),
            'icon': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: fa-solid fa-moon'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-5 h-5 text-accent rounded border-borderline focus:ring-accent'}),
        }

class FontForm(forms.ModelForm):
    class Meta:
        model = Font
        fields = ['name', 'font_family', 'font_filename', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: Inter Regular'}),
            'font_family': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: Inter'}),
            'font_filename': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-xl p-3 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: Inter_18pt-Regular.ttf'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-5 h-5 text-accent rounded border-borderline focus:ring-accent'}),
        }

class SiteConfigForm(forms.ModelForm):
    class Meta:
        model = SiteConfig
        fields = [
            'company_name', 'portal_title', 
            'portal_name_p1', 'portal_name_p2', 
            'backoffice_name_p1', 'backoffice_name_p2', 
            'logo_image', 'favicon_image', 'welcome_text', 'footer_text'
        ]
        widgets = {
            'company_name': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent transition-colors', 'placeholder': 'Örn: TechCorp'}),
            'portal_title': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent transition-colors', 'placeholder': 'Sekmede yazacak başlık'}),
            
            # Bölümlü İsim Alanları
            'portal_name_p1': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: AI'}),
            'portal_name_p2': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: Portal'}),
            'backoffice_name_p1': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: Back'}),
            'backoffice_name_p2': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent', 'placeholder': 'Örn: office'}),
            
            'welcome_text': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent transition-colors'}),
            'footer_text': forms.TextInput(attrs={'class': 'w-full bg-main border border-borderline rounded-lg px-4 py-2.5 text-sm text-primary focus:outline-none focus:border-accent transition-colors'}),
            
            'logo_image': forms.FileInput(attrs={
                'class': 'w-full text-sm text-muted file:mr-4 file:py-2.5 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 cursor-pointer border border-borderline rounded-lg bg-main p-1',
                'accept': '.svg, .png, .jpg, .jpeg'
            }),
            'favicon_image': forms.FileInput(attrs={
                'class': 'w-full text-sm text-muted file:mr-4 file:py-2.5 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 cursor-pointer border border-borderline rounded-lg bg-main p-1',
                'accept': '.svg, .png, .ico, .jpg, .jpeg'
            }),
        }

    def clean_logo_image(self):
        logo = self.cleaned_data.get('logo_image')
        if logo and hasattr(logo, 'size'):
            if logo.size > 2 * 1024 * 1024:  # 2MB Limit
                raise forms.ValidationError("Logo dosyası 2MB'den büyük olamaz.")
        return logo

    def clean_favicon_image(self):
        fav = self.cleaned_data.get('favicon_image')
        if fav and hasattr(fav, 'size'):
            if fav.size > 1 * 1024 * 1024:  # 1MB Limit
                raise forms.ValidationError("Favicon dosyası 1MB'den büyük olamaz.")
        return fav