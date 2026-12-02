from django.db import migrations

from shop.policy_content import PRIVACY_POLICY, STORE_TERMS


LINKS = {
    'shop': [('All products', '/shop'), ('Categories', '/categories'), ('Your bag', '/cart')],
    'help': [('About us', '/about'), ('Contact', '/contact'), ('Account', '/account')],
    'policy': [('Privacy policy', '/privacy'), ('Terms & conditions', '/terms')],
    'social': [('Instagram', ''), ('Facebook', ''), ('YouTube', '')],
}


def seed_footer(apps, schema_editor):
    alias = schema_editor.connection.alias
    sites = apps.get_model('shop', 'Site').objects.using(alias)
    sites.filter(privacy='Demo policy: account and order information is used to fulfil orders.').update(privacy=PRIVACY_POLICY)
    sites.filter(terms='Demo store. No real fulfilment is offered.').update(terms=STORE_TERMS)
    links = apps.get_model('shop', 'FooterLink').objects.using(alias)
    for group, entries in LINKS.items():
        for position, (label, destination) in enumerate(entries, start=1):
            links.get_or_create(group=group, label=label, defaults={
                'position': position, 'destination': destination, 'active': bool(destination),
            })


class Migration(migrations.Migration):
    dependencies = [('shop', '0012_footer_links_and_policies')]
    operations = [migrations.RunPython(seed_footer, migrations.RunPython.noop)]
