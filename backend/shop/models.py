import uuid

from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, URLValidator
from django.templatetags.static import static

from .policy_content import PRIVACY_POLICY, STORE_TERMS


class StorefrontImage(models.Model):
 image_asset = models.CharField(max_length=150, blank=True, editable=False)
 image_upload = models.ImageField(upload_to='storefront/%Y/%m/', blank=True)

 class Meta:
  abstract = True

 @property
 def image_url(self):
  if self.image_upload:
   return self.image_upload.url
  external_url = getattr(self, 'image', '') or getattr(self, 'banner', '')
  if external_url:
   return external_url
  if self.image_asset:
   return static(self.image_asset)
  return ''


class Category(StorefrontImage):
 name=models.CharField(max_length=100,unique=True)
 image=models.URLField(blank=True, verbose_name='external image URL')
 storefront_order = models.PositiveIntegerField(default=0)
 def __str__(self): return self.name
class Product(StorefrontImage):
 category=models.ForeignKey(Category,on_delete=models.PROTECT)
 name=models.CharField(max_length=150)
 description=models.TextField()
 price=models.DecimalField(max_digits=10,decimal_places=2,validators=[MinValueValidator(1)])
 stock=models.PositiveIntegerField(default=0)
 image=models.URLField(blank=True)
 featured=models.BooleanField(default=False)
 active=models.BooleanField(default=True)
 carousel_order = models.PositiveIntegerField(null=True, blank=True, help_text='Leave blank to hide from the hero carousel. Lower numbers appear first.')
 alternate_image = models.URLField(blank=True, verbose_name='alternate photo URL')
 alternate_upload = models.ImageField(upload_to='storefront/alternate/%Y/%m/', blank=True, verbose_name='alternate photo upload')
 alternate_asset = models.CharField(max_length=150, blank=True, editable=False)

 @property
 def alternate_image_url(self):
  if self.alternate_upload:
   return self.alternate_upload.url
  if self.alternate_image:
   return self.alternate_image
  return static(self.alternate_asset) if self.alternate_asset else ''

 def __str__(self): return self.name
class Site(StorefrontImage):
 brand=models.CharField(max_length=100,default='Velora Beauty')
 headline=models.CharField(max_length=200,default='Everyday care. Timeless glow.')
 subtitle=models.TextField(default='Discover thoughtfully selected everyday essentials.')
 banner=models.URLField(blank=True)
 promotion=models.CharField(max_length=200,default='Discover the everyday collection')
 email=models.EmailField(default='hello@velora.example')
 contact_phone = models.CharField(max_length=32, default='+918838816692')
 contact_address = models.TextField(default='T. Nagar, Chennai, Tamil Nadu, India')
 about=models.TextField(default='Velora is a demonstration skincare store.')
 privacy=models.TextField(default=PRIVACY_POLICY)
 terms=models.TextField(default=STORE_TERMS)
 hero_label=models.CharField(max_length=100, default='The everyday collection', blank=True)
 hero_button=models.CharField(max_length=100, default='Explore collection')
 hero_ticker = models.TextField(
  blank=True,
  default='Face care for your daily routine\nSerums and moisturizers\nBody and hair care\nGift sets for sharing\nFind your routine with the Skin Quiz',
  help_text='Enter one short phrase per line. Leave blank to hide the strip below the hero.',
 )
 category_heading=models.CharField(max_length=100, default='Shop by category')
 featured_heading=models.CharField(max_length=100, default='Discover our favourites')
 shop_heading=models.CharField(max_length=100, default='The collection')
 promotion_button=models.CharField(max_length=100, default='Explore all essentials')
 discovery_heading = models.CharField(max_length=120, default='Find your everyday ritual')
 discovery_intro = models.CharField(max_length=240, default='Choose a category to discover essentials for your routine.')
 faq_heading = models.CharField(max_length=120, default='Frequently asked questions')
 reviews_heading = models.CharField(max_length=120, default='From the Velora community')

 class Meta:
  verbose_name = 'storefront settings'
  verbose_name_plural = 'storefront settings'

 def __str__(self):
  return self.brand


class FooterLink(models.Model):
 class Group(models.TextChoices):
  SHOP = 'shop', 'Shop'
  HELP = 'help', 'Help'
  POLICY = 'policy', 'Policies'
  SOCIAL = 'social', 'Social profiles'

 group = models.CharField(max_length=12, choices=Group.choices)
 label = models.CharField(max_length=60)
 destination = models.CharField(max_length=300, blank=True, help_text='Use an internal path such as /contact or an HTTPS profile URL.')
 position = models.PositiveIntegerField(default=0)
 active = models.BooleanField(default=False)

 class Meta:
  ordering = ('position', 'pk')
  constraints = [models.UniqueConstraint(fields=('group', 'label'), name='unique_footer_link_label')]

 def __str__(self):
  return self.label

 def clean(self):
  super().clean()
  destination = self.destination.strip()
  if not destination and not self.active:
   return
  if (self.group != self.Group.SOCIAL and destination.startswith('/')
      and not destination.startswith('//') and '\\' not in destination and not any(c.isspace() for c in destination)):
   return
  try:
   URLValidator(schemes=['https'])(destination)
  except ValidationError as error:
   message = 'Enter an HTTPS profile URL.' if self.group == self.Group.SOCIAL else 'Enter an internal path or an HTTPS URL.'
   raise ValidationError({'destination': message}) from error


class EditorialBlock(StorefrontImage):
 class Placement(models.TextChoices):
  STORY = 'story', 'Homepage story'
  NEWSLETTER = 'newsletter', 'Homepage newsletter'
  FOOTER = 'footer', 'Site-wide footer'
  ABOUT = 'about', 'About page'
  JOURNAL = 'journal', 'Blog page'

 placement = models.CharField(max_length=20, unique=True, choices=Placement.choices)
 heading = models.CharField(max_length=140)
 body = models.TextField(blank=True)
 image = models.URLField(blank=True, verbose_name='external image URL')
 active = models.BooleanField(default=True)

 def __str__(self):
  return self.get_placement_display()


class StoreFAQ(models.Model):
 question = models.CharField(max_length=180)
 answer = models.TextField()
 position = models.PositiveIntegerField(default=0)
 published = models.BooleanField(default=True)

 class Meta:
  ordering = ['position', 'pk']
  verbose_name = 'store FAQ'
  verbose_name_plural = 'store FAQs'

 def __str__(self):
  return self.question


class StoreReview(models.Model):
 product = models.ForeignKey(Product, on_delete=models.PROTECT)
 display_name = models.CharField(max_length=80)
 text = models.TextField(max_length=1200)
 rating = models.PositiveSmallIntegerField(choices=[(star, str(star)) for star in range(1, 6)])
 published = models.BooleanField(default=False)
 is_demo = models.BooleanField(default=False, verbose_name='fictional sample')
 created = models.DateTimeField(auto_now_add=True)

 def __str__(self):
  return f'{self.display_name} – {self.product}'


class NewsletterSubscriber(models.Model):
 email = models.EmailField(unique=True)
 subscribed_at = models.DateTimeField(auto_now_add=True)
 confirmation_sent_at = models.DateTimeField(null=True, blank=True)

 def __str__(self):
  return self.email


class Order(models.Model):
 class PaymentMethod(models.TextChoices):
  RAZORPAY='razorpay','Razorpay'
  COD='cod','Cash on delivery'
 STATUSES=[(s,s) for s in ['Order Placed','Processing','Shipped','Out for Delivery','Delivered']]
 user=models.ForeignKey(User,on_delete=models.PROTECT)
 address=models.TextField()
 total=models.DecimalField(max_digits=12,decimal_places=2)
 payment_method=models.CharField(max_length=10,choices=PaymentMethod.choices,default=PaymentMethod.RAZORPAY)
 status=models.CharField(max_length=30,choices=STATUSES,default='Order Placed')
 paid=models.BooleanField(default=False)
 created=models.DateTimeField(auto_now_add=True)
 def __str__(self): return f'VEL-{self.pk}'
class OrderItem(models.Model):
 order=models.ForeignKey(Order,on_delete=models.CASCADE,related_name='items')
 product=models.ForeignKey(Product,on_delete=models.PROTECT)
 quantity=models.PositiveIntegerField()
 price=models.DecimalField(max_digits=10,decimal_places=2)
class Payment(models.Model):
 order=models.ForeignKey(Order,on_delete=models.PROTECT,related_name='payments')
 gateway_order=models.CharField(max_length=100,unique=True)
 gateway_payment=models.CharField(max_length=100,blank=True)
 state=models.CharField(max_length=30,default='Pending')
 created=models.DateTimeField(auto_now_add=True)
class StatusHistory(models.Model):
 order=models.ForeignKey(Order,on_delete=models.CASCADE,related_name='history')
 status=models.CharField(max_length=30)
 created=models.DateTimeField(auto_now_add=True)
class Contact(models.Model):
 name=models.CharField(max_length=100)
 email=models.EmailField()
 message=models.TextField()
 created=models.DateTimeField(auto_now_add=True)
 resolved=models.BooleanField(default=False)
class ChatConversation(models.Model):
 id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
 name=models.CharField(max_length=100,default='Guest')
 email=models.EmailField(blank=True,default='')
 is_open=models.BooleanField(default=True)
 created=models.DateTimeField(auto_now_add=True)
 updated=models.DateTimeField(auto_now=True)
 def __str__(self): return f'{self.name} ({self.email})' if self.email else self.name
class ChatMessage(models.Model):
 class Sender(models.TextChoices):
  CUSTOMER='customer','Customer'
  ASSISTANT='assistant','Beauty assistant'
  STAFF='staff','Staff'
 conversation=models.ForeignKey(ChatConversation,on_delete=models.CASCADE,related_name='messages')
 sender=models.CharField(max_length=10,choices=Sender.choices,default=Sender.CUSTOMER)
 content=models.CharField(max_length=1000)
 created=models.DateTimeField(auto_now_add=True)
 class Meta:
  ordering=('created','pk')
 def __str__(self): return f'{self.get_sender_display()}: {self.content[:60]}'
class EmailOTP(models.Model):
 class Purpose(models.TextChoices):
  REGISTRATION='registration','Registration'
  PASSWORD_RESET='password_reset','Password reset'
 email=models.EmailField()
 purpose=models.CharField(max_length=20,choices=Purpose.choices)
 username=models.CharField(max_length=150,blank=True)
 password_hash=models.CharField(max_length=128,blank=True)
 code_hash=models.CharField(max_length=128)
 expires_at=models.DateTimeField()
 sent_at=models.DateTimeField()
 window_started_at=models.DateTimeField()
 send_count=models.PositiveSmallIntegerField(default=1)
 attempts=models.PositiveSmallIntegerField(default=0)
 class Meta:
  constraints=[models.UniqueConstraint(fields=('email','purpose'),name='unique_email_otp_purpose')]
 def __str__(self): return f'{self.email} ({self.get_purpose_display()})'
class EmailLog(models.Model):
 recipient=models.EmailField()
 subject=models.CharField(max_length=200)
 result=models.TextField()
 created=models.DateTimeField(auto_now_add=True)
