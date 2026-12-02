from django.db import migrations
from django.utils.text import slugify


PRODUCTS = (
    'gentle-daily-cleanser',
    'rose-toner',
    'cream-cleanser',
    'hydrating-serum',
    'botanical-serum',
    'daily-serum',
    'daily-cream',
    'light-gel-cream',
    'night-cream',
    'body-lotion',
    'body-wash',
    'hand-cream',
    'gentle-shampoo',
    'daily-conditioner',
    'hair-mask',
    'daily-essentials-set',
    'care-ritual-set',
    'travel-collection',
)
CATEGORIES = ('face-care', 'serums', 'moisturizers', 'body-care', 'hair-care', 'gift-sets')


def assign_photos(apps, schema_editor):
    database = schema_editor.connection.alias
    products = apps.get_model('shop', 'Product').objects.using(database)
    for pk, name in products.filter(image_asset='').values_list('pk', 'name').iterator():
        slug = slugify(name)
        if slug in PRODUCTS:
            products.filter(pk=pk).update(image_asset=f'shop/images/products/{slug}.jpg')

    categories = apps.get_model('shop', 'Category').objects.using(database)
    for pk, name in categories.filter(image_asset='').values_list('pk', 'name').iterator():
        slug = slugify(name)
        if slug in CATEGORIES:
            categories.filter(pk=pk).update(image_asset=f'shop/images/{slug}.webp')

    apps.get_model('shop', 'Site').objects.using(database).filter(image_asset='').update(
        image_asset='shop/images/collection.webp'
    )


class Migration(migrations.Migration):
    dependencies = [('shop', '0002_storefront_management')]
    operations = [migrations.RunPython(assign_photos, migrations.RunPython.noop)]
