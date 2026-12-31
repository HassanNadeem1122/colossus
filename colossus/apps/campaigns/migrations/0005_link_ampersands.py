from django.db import migrations
from django.db.models import F, Value
from django.db.models.functions import Replace


def repair(apps, schema_editor):
    """
    Links with two or more parameters were saved the way they stand in HTML,
    and whoever clicked one arrived with "&amp;" in the address.
    """
    Link = apps.get_model('campaigns', 'Link')
    Link.objects.filter(url__contains='&amp;').update(url=Replace(F('url'), Value('&amp;'), Value('&')))


class Migration(migrations.Migration):

    dependencies = [
        ('campaigns', '0004_campaign_tag'),
    ]

    operations = [
        migrations.RunPython(repair, migrations.RunPython.noop),
    ]
