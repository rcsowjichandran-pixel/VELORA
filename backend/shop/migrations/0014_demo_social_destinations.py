from django.db import migrations


def add_demo_destinations(apps, schema_editor):
    links = apps.get_model('shop', 'FooterLink').objects.using(schema_editor.connection.alias)
    for label, destination in (
        ('Instagram', 'https://www.instagram.com/'),
        ('Facebook', 'https://www.facebook.com/'),
        ('YouTube', 'https://www.youtube.com/'),
    ):
        links.filter(group='social', label=label, destination='').update(destination=destination, active=True)


class Migration(migrations.Migration):
    dependencies = [('shop', '0013_seed_footer_links_and_policies')]
    operations = [migrations.RunPython(add_demo_destinations, migrations.RunPython.noop)]
