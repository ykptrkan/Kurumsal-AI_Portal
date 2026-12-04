from django.apps import AppConfig

class SupportConfig(AppConfig):
    name = 'support'

    def ready(self):
        # Django başlarken sinyalleri belleğe yükler
        import support.signals