from django.core.management.base import BaseCommand
from django.utils.text import slugify
from shop.models import Category,Product,Site,StoreReview
from shop.demo_review_content import DEMO_REVIEWS

CAROUSEL = (
 'Hydrating Serum', 'Daily Cream', 'Night Cream', 'Gentle Daily Cleanser',
 'Rose Toner', 'Botanical Serum', 'Body Lotion', 'Gentle Shampoo', 'Daily Essentials Set',
)
CAROUSEL_ORDER = {name: position for position, name in enumerate(CAROUSEL, start=1)}
class Command(BaseCommand):
 def handle(self,*args,**kwargs):
  Site.objects.get_or_create(pk=1, defaults={'image_asset': 'shop/images/editorial/hero.webp'})
  data={'Face care':['Gentle Daily Cleanser','Rose Toner','Cream Cleanser'],'Serums':['Hydrating Serum','Botanical Serum','Daily Serum'],'Moisturizers':['Daily Cream','Light Gel Cream','Night Cream'],'Body care':['Body Lotion','Body Wash','Hand Cream'],'Hair care':['Gentle Shampoo','Daily Conditioner','Hair Mask'],'Gift sets':['Daily Essentials Set','Care Ritual Set','Travel Collection']}
  for position,(cat,names) in enumerate(data.items(), start=1):
   c,_=Category.objects.get_or_create(name=cat, defaults={'image_asset': f'shop/images/{slugify(cat)}.webp', 'storefront_order': position})
   for i,n in enumerate(names):
    slug=slugify(n)
    Product.objects.get_or_create(name=n, defaults={
     'category': c,
     'description': 'A fictional Velora product for this demonstration store. Explore our everyday personal care collection.',
     'price': 399+i*150,
     'stock': 20,
     'featured': i==0,
     'image_asset': f'shop/images/products/{slug}.jpg',
     'alternate_asset': f'shop/images/products/alternate/{slug}.jpg',
     'carousel_order': CAROUSEL_ORDER.get(n),
    })
  for product_name,display_name,rating,text in DEMO_REVIEWS:
   product=Product.objects.filter(name=product_name).order_by('pk').first()
   if product:
    StoreReview.objects.get_or_create(product=product, display_name=display_name, is_demo=True, defaults={
     'rating': rating, 'text': text, 'published': True,
    })
