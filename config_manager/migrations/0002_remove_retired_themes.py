from django.db import migrations
from django.db.models import Q


def remove_retired_themes(apps, schema_editor):
    Theme = apps.get_model('config_manager', 'Theme')
    User = apps.get_model('accounts', 'CustomUser')
    alias = schema_editor.connection.alias
    retired = Theme.objects.using(alias).filter(
        Q(code__in=['saloni-dark', 'saloni-light']) |
        Q(css_filename__in=['saloni-dark.css', 'saloni-light.css']))
    # Boş tema tercihi mevcut arayüzde dark.css varsayılanına düşer.
    User.objects.using(alias).filter(theme_id__in=retired.values('pk')).update(theme_id=None)
    retired.delete()


class Migration(migrations.Migration):
    dependencies = [('config_manager', '0001_initial'), ('accounts', '0001_initial')]
    operations = [migrations.RunPython(remove_retired_themes, migrations.RunPython.noop)]
