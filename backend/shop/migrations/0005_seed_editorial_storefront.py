from django.db import migrations


CAROUSEL = (
    'Hydrating Serum', 'Daily Cream', 'Night Cream', 'Gentle Daily Cleanser',
    'Rose Toner', 'Botanical Serum', 'Body Lotion', 'Gentle Shampoo', 'Daily Essentials Set',
)
CATEGORIES = ('Face care', 'Serums', 'Moisturizers', 'Body care', 'Hair care', 'Gift sets')
EDITORIAL = {
    'story': ('Care that fits your day', 'Velora brings face, body and hair care into one collection, so you can build a routine around the essentials you use every day.'),
    'newsletter': ('The Velora newsletter', 'Sign up for news about new collections, offers and ideas for your everyday routine.'),
    'footer': ('Everyday care, the Velora way', 'Explore face, body and hair care for your daily routine.'),
}
FAQS = (
    ('How can I find products for my routine?', 'Browse by category or use the search box in the shop. Each product page shows its description, price and availability.'),
    ('Where can I check my order?', 'Sign in and open Account, then choose the order you want to track.'),
    ('How can I get help?', 'Use the contact form to send your question to Velora.'),
)


def seed_editorial(apps, schema_editor):
    alias = schema_editor.connection.alias
    site = apps.get_model('shop', 'Site').objects.using(alias)
    site.get_or_create(pk=1, defaults={'image_asset': 'shop/images/editorial/hero.webp'})
    site.filter(image_asset__in=['', 'shop/images/collection.webp']).update(
        image_asset='shop/images/editorial/hero.webp'
    )
    blocks = apps.get_model('shop', 'EditorialBlock').objects.using(alias)
    for placement, (heading, body) in EDITORIAL.items():
        blocks.get_or_create(placement=placement, defaults={
            'heading': heading, 'body': body, 'image_asset': f'shop/images/editorial/{placement}.webp',
        })
    faqs = apps.get_model('shop', 'StoreFAQ').objects.using(alias)
    for position, (question, answer) in enumerate(FAQS, start=1):
        faqs.get_or_create(question=question, defaults={'answer': answer, 'position': position})
    products = apps.get_model('shop', 'Product').objects.using(alias)
    for position, name in enumerate(CAROUSEL, start=1):
        products.filter(name=name, carousel_order__isnull=True).update(carousel_order=position)
    categories = apps.get_model('shop', 'Category').objects.using(alias)
    for position, name in enumerate(CATEGORIES, start=1):
        categories.filter(name=name, storefront_order=0).update(storefront_order=position)


class Migration(migrations.Migration):
    dependencies = [('shop', '0004_editorial_storefront')]
    operations = [migrations.RunPython(seed_editorial, migrations.RunPython.noop)]
