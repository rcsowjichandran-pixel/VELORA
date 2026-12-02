from django.db import migrations
from django.utils.text import slugify


PRODUCTS = {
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
}


def assign_alternates(apps, schema_editor):
    products = apps.get_model('shop', 'Product').objects.using(schema_editor.connection.alias)
    for pk, name in products.filter(alternate_asset='').values_list('pk', 'name').iterator():
        slug = slugify(name)
        if slug in PRODUCTS:
            products.filter(pk=pk).update(alternate_asset=f'shop/images/products/alternate/{slug}.jpg')


class Migration(migrations.Migration):
    dependencies = [('shop', '0008_product_alternate_photo')]
    operations = [migrations.RunPython(assign_alternates, migrations.RunPython.noop)]
