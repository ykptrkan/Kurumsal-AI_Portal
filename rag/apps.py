from django.apps import AppConfig


class RagConfig(AppConfig):
    name = 'rag'

    def ready(self):
        from . import signals  # noqa: F401
