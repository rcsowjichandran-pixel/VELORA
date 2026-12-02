from django.db import migrations


def seed_pages(apps, schema_editor):
    blocks = apps.get_model('shop', 'EditorialBlock').objects.using(schema_editor.connection.alias)
    blocks.get_or_create(placement='about', defaults={
        'heading': 'Thoughtful essentials for the routines you return to.',
        'body': (
            'Start with the essentials\n'
            'A routine can be as simple as a few products you enjoy using consistently. '
            'Explore cleansers, serums and moisturizers for the steps you want to keep.\n\n'
            'Make room for body and hair care\n'
            'From a hand cream by the sink to a hair mask on wash day, small rituals make space for care in a busy week.\n\n'
            'Find something worth sharing\n'
            'Browse gift sets and travel collections when you want to share a favourite or pack a smaller routine.'
        ),
    })
    blocks.get_or_create(placement='journal', defaults={
        'heading': 'A simple routine, one step at a time',
        'body': (
            'Start by looking at what you already reach for every day. Pick the category you’re curious about and compare the product descriptions before deciding what fits.\n\n'
            'For a travel bag, choose familiar essentials you know you’ll use. '
            'If you’re shopping for someone else, a care set gives them a few things to try.'
        ),
    })


class Migration(migrations.Migration):
    dependencies = [('shop', '0006_about_and_blog')]
    operations = [migrations.RunPython(seed_pages, migrations.RunPython.noop)]
