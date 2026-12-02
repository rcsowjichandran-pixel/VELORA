from django.db import migrations

from shop.demo_review_content import DEMO_REVIEWS


def seed_demo_reviews(apps, schema_editor):
    alias = schema_editor.connection.alias
    products = apps.get_model('shop', 'Product').objects.using(alias)
    reviews = apps.get_model('shop', 'StoreReview').objects.using(alias)
    for product_name, display_name, rating, text in DEMO_REVIEWS:
        product = products.filter(name=product_name).order_by('pk').first()
        if product:
            reviews.get_or_create(product=product, display_name=display_name, is_demo=True, defaults={
                'rating': rating, 'text': text, 'published': True,
            })


class Migration(migrations.Migration):
    dependencies = [('shop', '0010_demo_reviews')]
    operations = [migrations.RunPython(seed_demo_reviews, migrations.RunPython.noop)]
