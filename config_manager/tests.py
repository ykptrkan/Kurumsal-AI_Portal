from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase

from .models import Theme


class RetiredThemeMigrationTests(TestCase):
    def test_retired_themes_are_removed_and_users_fall_back(self):
        dark = Theme.objects.create(name='Old dark', code='saloni-dark', css_filename='saloni-dark.css')
        light = Theme.objects.create(name='Old light', code='custom-name', css_filename='saloni-light.css')
        keep = Theme.objects.create(name='Custom', code='custom', css_filename='nord.css')
        users = [get_user_model().objects.create_user(username=f'theme-{index}', theme=theme)
                 for index, theme in enumerate((dark, light, keep))]
        migration = import_module('config_manager.migrations.0002_remove_retired_themes')
        migration.remove_retired_themes(apps, SimpleNamespace(connection=connection))
        for user in users:
            user.refresh_from_db()
        self.assertEqual([user.theme_id for user in users], [None, None, keep.pk])
        self.assertEqual(list(Theme.objects.values_list('pk', flat=True)), [keep.pk])
