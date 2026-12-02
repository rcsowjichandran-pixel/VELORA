from rest_framework import serializers, permissions
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.throttling import AnonRateThrottle
from django.shortcuts import get_object_or_404
from django.db import IntegrityError, transaction
from django.db.models import F, Prefetch
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from .models import *
from .views import (
 Register,
 client,
 notify_email,
 notify_order_confirmation,
 notify_payment_confirmation,
 notify_registration_confirmation,
)
from .chat import ChatProviderError, create_chat_message, generate_assistant_reply
from .auth_verification import (
 EmailDeliveryError, OTPRateLimitError, issue_email_otp, reset_account_password,
 verify_registration_otp,
)

class StorefrontImageSerializer(serializers.ModelSerializer):
 image_url = serializers.SerializerMethodField()

 def get_image_url(self, obj):
  url = obj.image_url
  return self.context['request'].build_absolute_uri(url) if url else ''


class CategorySerializer(StorefrontImageSerializer):
 class Meta:
  model = Category
  fields = ('id', 'name', 'image', 'image_url', 'storefront_order')
class ProductSerializer(StorefrontImageSerializer):
 category_name=serializers.CharField(source='category.name',read_only=True)
 illustrative_photo = serializers.SerializerMethodField()
 alternate_image_url = serializers.SerializerMethodField()

 def get_alternate_image_url(self, obj):
  url = obj.alternate_image_url
  return self.context['request'].build_absolute_uri(url) if url else ''

 def get_illustrative_photo(self, obj):
  return bool(obj.image_asset and not obj.image_upload and not obj.image)

 class Meta:
  model = Product
  fields = ('id', 'category', 'category_name', 'name', 'description', 'price', 'stock',
            'image', 'image_url', 'alternate_image_url', 'illustrative_photo', 'featured', 'active', 'carousel_order')

class EditorialSerializer(StorefrontImageSerializer):
 class Meta:
  model = EditorialBlock
  fields = ('heading', 'body', 'image_url')

class FAQSerializer(serializers.ModelSerializer):
 class Meta:
  model = StoreFAQ
  fields = ('id', 'question', 'answer')

class PublicReviewSerializer(serializers.ModelSerializer):
 product_name = serializers.CharField(source='product.name')

 class Meta:
  model = StoreReview
  fields = ('id', 'product', 'product_name', 'display_name', 'text', 'rating', 'is_demo')

class FooterLinkSerializer(serializers.ModelSerializer):
 class Meta:
  model = FooterLink
  fields = ('id', 'group', 'label', 'destination')

class SiteSerializer(StorefrontImageSerializer):
 class Meta:
  model = Site
  fields = ('id', 'brand', 'headline', 'subtitle', 'banner', 'image_url', 'promotion', 'email', 'contact_phone', 'contact_address',
            'about', 'privacy', 'terms', 'hero_label', 'hero_button', 'hero_ticker', 'category_heading',
            'featured_heading', 'shop_heading', 'promotion_button', 'discovery_heading',
            'discovery_intro', 'faq_heading', 'reviews_heading')
class ItemSerializer(serializers.ModelSerializer):
 name=serializers.CharField(source='product.name')
 class Meta: model=OrderItem; fields=['name','quantity','price']
class StatusHistorySerializer(serializers.ModelSerializer):
 class Meta: model=StatusHistory; fields=['status','created']
class OrderSerializer(serializers.ModelSerializer):
 items=ItemSerializer(many=True)
 history=StatusHistorySerializer(many=True,read_only=True)
 payment_state=serializers.SerializerMethodField()
 def get_payment_state(self,obj):
  payments=obj.payments.all()
  return payments[0].state if payments else None
 class Meta: model=Order; fields=['id','address','total','payment_method','payment_state','status','paid','created','items','history']
class ContactSerializer(serializers.ModelSerializer):
 class Meta: model=Contact; fields=['name','email','message']
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def catalog(r):
 p=Product.objects.filter(active=True).select_related('category')
 if r.query_params.get('q'): p=p.filter(name__icontains=r.query_params['q'])
 if r.query_params.get('category','').isdigit(): p=p.filter(category_id=r.query_params['category'])
 if r.query_params.get('sort') in ['price','-price']: p=p.order_by(r.query_params['sort'])
 return Response(ProductSerializer(p,many=True,context={'request':r}).data)
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def product(r,pk): return Response(ProductSerializer(get_object_or_404(Product.objects.select_related('category'),pk=pk,active=True),context={'request':r}).data)
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def categories(r): return Response(CategorySerializer(Category.objects.order_by('storefront_order','pk'),many=True,context={'request':r}).data)
@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def site(r):
 context = {'request': r}
 data = SiteSerializer(Site.objects.first() or Site(), context=context).data
 data['editorial'] = {
  block.placement: EditorialSerializer(block, context=context).data
  for block in EditorialBlock.objects.filter(active=True)
 }
 data['faqs'] = FAQSerializer(StoreFAQ.objects.filter(published=True), many=True).data
 data['footer_links'] = FooterLinkSerializer(FooterLink.objects.filter(active=True).exclude(destination=''), many=True).data
 reviews = StoreReview.objects.filter(published=True, product__active=True).select_related('product')
 data['reviews'] = PublicReviewSerializer(reviews.order_by('is_demo', '-created', '-pk')[:12], many=True).data
 return Response(data)

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AnonRateThrottle])
def subscribe(r):
 form = NewsletterSignupSerializer(data=r.data)
 form.is_valid(raise_exception=True)
 email = form.validated_data['email'].lower()
 subscriber, _ = NewsletterSubscriber.objects.get_or_create(email=email)
 if settings.EMAIL_BACKEND in (
  'django.core.mail.backends.console.EmailBackend',
  'django.core.mail.backends.dummy.EmailBackend',
  'django.core.mail.backends.filebased.EmailBackend',
 ):
  return Response({'message': 'You are subscribed. Email delivery is not configured on this server.'})

 pending = NewsletterSubscriber.objects.filter(pk=subscriber.pk, confirmation_sent_at__isnull=True)
 with transaction.atomic():
  if not pending.update(confirmation_sent_at=timezone.now()):
   return Response({'message': 'You are already subscribed.'})
  sent = notify_email(
   email,
   'Welcome to the Velora newsletter',
   'Thanks for signing up for the Velora Beauty newsletter. Your subscription is confirmed.\n\n'
   'You are on the list for updates about collections, offers, and ideas for your everyday routine.\n\n'
   'Velora Beauty',
  )
  if not sent:
   NewsletterSubscriber.objects.filter(pk=subscriber.pk).update(confirmation_sent_at=None)
 if not sent:
  return Response({'detail': 'Your signup was saved, but the confirmation could not be sent. Please try again later.'}, status=503)
 return Response({'message': 'You are subscribed. Check your inbox for a confirmation.'})


class NewsletterSignupSerializer(serializers.Serializer):
 email = serializers.EmailField(max_length=254)

class ReviewSubmissionSerializer(serializers.ModelSerializer):
 class Meta:
  model = StoreReview
  fields = ('display_name', 'text', 'rating')

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def submit_review(r, pk):
 product = get_object_or_404(Product, pk=pk, active=True)
 review = ReviewSubmissionSerializer(data=r.data)
 review.is_valid(raise_exception=True)
 review.save(product=product)
 return Response({'message': 'Thanks. Your review was submitted for approval.'}, status=201)
@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AnonRateThrottle])
def register(r):
 f=Register(r.data)
 if not f.is_valid(): raise APIValidationError(f.errors.get_json_data())
 pending_user=f.save(commit=False)
 try:
  issue_email_otp(
   pending_user.email.lower(),
   EmailOTP.Purpose.REGISTRATION,
   username=pending_user.username,
   password_hash=pending_user.password,
  )
 except OTPRateLimitError as error:
  return Response({'detail':str(error)},status=429)
 except EmailDeliveryError as error:
  return Response({'detail':str(error)},status=503)
 return Response({'message':'Verification code sent. Enter it to finish creating your account.'},status=202)

class EmailOTPSerializer(serializers.Serializer):
 email=serializers.EmailField(max_length=254)
 code=serializers.RegexField(regex=r'^\d{6}$',max_length=6,min_length=6)

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AnonRateThrottle])
def verify_registration(r):
 serializer=EmailOTPSerializer(data=r.data)
 serializer.is_valid(raise_exception=True)
 try:
  user=verify_registration_otp(serializer.validated_data['email'].lower(),serializer.validated_data['code'])
 except IntegrityError:
  return Response({'detail':'The username or email is already registered. Please sign in instead.'},status=409)
 if not user:
  raise APIValidationError({'code':'The code is invalid or expired. Request a new code and try again.'})
 notify_registration_confirmation(user)
 return Response({'username':user.username},status=201)

class PasswordResetRequestSerializer(serializers.Serializer):
 email=serializers.EmailField(max_length=254)

PASSWORD_RESET_REQUEST_MESSAGE=(
 'We will send a reset code if an account matches that email. '
 'If you requested a code recently, wait one minute before trying again.'
)

class PasswordResetConfirmSerializer(EmailOTPSerializer):
 new_password1=serializers.CharField(write_only=True,trim_whitespace=False)
 new_password2=serializers.CharField(write_only=True,trim_whitespace=False)

 def validate(self,attrs):
  if attrs['new_password1']!=attrs['new_password2']:
   raise serializers.ValidationError({'new_password2':'The passwords do not match.'})
  user=User.objects.filter(email__iexact=attrs['email'],is_active=True).first()
  if user:
   try:
    validate_password(attrs['new_password1'],user)
   except DjangoValidationError as error:
    raise serializers.ValidationError({'new_password1':error.messages}) from error
  return attrs

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AnonRateThrottle])
def request_password_reset(r):
 serializer=PasswordResetRequestSerializer(data=r.data)
 serializer.is_valid(raise_exception=True)
 email=serializer.validated_data['email'].lower()
 user=User.objects.filter(email__iexact=email,is_active=True).first()
 if user:
  try:
   issue_email_otp(email,EmailOTP.Purpose.PASSWORD_RESET)
  except OTPRateLimitError:
   return Response({'message':PASSWORD_RESET_REQUEST_MESSAGE},status=202)
  except EmailDeliveryError as error:
   return Response({'detail':str(error)},status=503)
 return Response({'message':PASSWORD_RESET_REQUEST_MESSAGE},status=202)

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
@throttle_classes([AnonRateThrottle])
def confirm_password_reset(r):
 serializer=PasswordResetConfirmSerializer(data=r.data)
 serializer.is_valid(raise_exception=True)
 changed=reset_account_password(
  serializer.validated_data['email'].lower(),
  serializer.validated_data['code'],
  serializer.validated_data['new_password1'],
 )
 if not changed:
  raise APIValidationError({'code':'The code is invalid or expired. Request a new code and try again.'})
 return Response({'message':'Password updated. You can now sign in.'})

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def contact(r):
 s=ContactSerializer(data=r.data);s.is_valid(raise_exception=True);s.save();return Response({'message':'Message received'},status=201)

class ChatConversationCreateSerializer(serializers.ModelSerializer):
 class Meta:
  model=ChatConversation
  fields=('id','name','email')
  read_only_fields=('id',)
  extra_kwargs={
   'name':{'required':False,'default':'Guest'},
   'email':{'required':False,'allow_blank':True,'default':''},
  }

class ChatMessageSerializer(serializers.ModelSerializer):
 class Meta:
  model=ChatMessage
  fields=('id','sender','content','created')
  read_only_fields=fields

class ChatMessageCreateSerializer(serializers.Serializer):
 content=serializers.CharField(max_length=1000,allow_blank=False,trim_whitespace=True)

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def create_chat_conversation(r):
 serializer=ChatConversationCreateSerializer(data=r.data)
 serializer.is_valid(raise_exception=True)
 conversation=serializer.save()
 return Response({'id':conversation.pk},status=201)

@api_view(['GET','POST'])
@permission_classes([permissions.AllowAny])
def chat_messages(r,pk):
 conversation=get_object_or_404(ChatConversation,pk=pk,is_open=True)
 if r.method=='GET':
  return Response(ChatMessageSerializer(conversation.messages.all(),many=True).data)
 serializer=ChatMessageCreateSerializer(data=r.data)
 serializer.is_valid(raise_exception=True)
 customer_message=create_chat_message(conversation,ChatMessage.Sender.CUSTOMER,serializer.validated_data['content'])
 try:
  answer=generate_assistant_reply(conversation,customer_message)
 except ChatProviderError as error:
  return Response({'detail':str(error)},status=503)
 assistant_message=create_chat_message(conversation,ChatMessage.Sender.ASSISTANT,answer)
 return Response({'messages':ChatMessageSerializer([customer_message,assistant_message],many=True).data},status=201)

@api_view(['GET'])
def account(r):
 orders=Order.objects.filter(user=r.user).prefetch_related(
  'items__product',
  Prefetch('history',queryset=StatusHistory.objects.order_by('created','pk')),
  Prefetch('payments',queryset=Payment.objects.order_by('-created','-pk')),
 ).order_by('-created')
 return Response({'username':r.user.username,'email':r.user.email,'orders':OrderSerializer(orders,many=True).data})
@api_view(['GET'])
def order(r,pk):
 order=get_object_or_404(
  Order.objects.prefetch_related(
   'items__product',
   Prefetch('history',queryset=StatusHistory.objects.order_by('created','pk')),
   Prefetch('payments',queryset=Payment.objects.order_by('-created','-pk')),
  ),
  pk=pk,
  user=r.user,
 )
 return Response(OrderSerializer(order).data)
class CheckoutSerializer(serializers.Serializer):
 address=serializers.CharField(min_length=10,max_length=1000)
 items=serializers.DictField(child=serializers.IntegerField(min_value=1),allow_empty=False)
 payment_method=serializers.ChoiceField(choices=Order.PaymentMethod.choices,default=Order.PaymentMethod.RAZORPAY)
@api_view(['POST'])
def checkout(r):
 s=CheckoutSerializer(data=r.data);s.is_valid(raise_exception=True);d=s.validated_data
 payment_method=d['payment_method']
 if payment_method==Order.PaymentMethod.RAZORPAY and (not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET):
  raise APIValidationError('Configure authorized Razorpay test credentials.')
 rows=[]
 for k,n in d['items'].items():
  if not k.isdigit(): raise APIValidationError('Invalid product')
  p=get_object_or_404(Product,pk=int(k),active=True)
  if n>p.stock: raise APIValidationError(f'Insufficient stock: {p.name}')
  rows.append((p,n))
 total=sum(p.price*n for p,n in rows)
 try:
  with transaction.atomic():
   o=Order.objects.create(user=r.user,address=d['address'],total=total,payment_method=payment_method)
   for p,n in rows:
    if payment_method==Order.PaymentMethod.COD:
     updated=Product.objects.filter(pk=p.pk,active=True,stock__gte=n).update(stock=F('stock')-n)
     if not updated: raise APIValidationError(f'Insufficient stock: {p.name}')
    OrderItem.objects.create(order=o,product=p,quantity=n,price=p.price)
   if payment_method==Order.PaymentMethod.COD:
    StatusHistory.objects.create(order=o,status=o.status)
    transaction.on_commit(lambda:notify_order_confirmation(o))
   else:
    g=client().order.create({'amount':int(total*100),'currency':'INR','receipt':str(o.pk)})
    pay=Payment.objects.create(order=o,gateway_order=g['id'])
 except APIValidationError:
  raise
 except Exception as error:
  raise APIValidationError('Payment initialization failed. Try again.') from error
 if payment_method==Order.PaymentMethod.COD:
  return Response({'order':o.pk,'payment_method':payment_method},status=201)
 return Response({'id':pay.pk,'order':o.pk,'order_id':g['id'],'amount':int(total*100),'key':settings.RAZORPAY_KEY_ID,'payment_method':payment_method})

class RetryPaymentSerializer(serializers.Serializer):
 payment_method=serializers.ChoiceField(choices=Order.PaymentMethod.choices)

@api_view(['POST'])
def retry_order_payment(r,pk):
 s=RetryPaymentSerializer(data=r.data);s.is_valid(raise_exception=True)
 payment_method=s.validated_data['payment_method']
 if payment_method==Order.PaymentMethod.RAZORPAY and (not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET):
  raise APIValidationError('Configure authorized Razorpay test credentials.')
 try:
  with transaction.atomic():
   o=get_object_or_404(Order.objects.select_for_update(),pk=pk,user=r.user)
   if o.paid: raise APIValidationError('This order has already been paid.')
   if o.payment_method!=Order.PaymentMethod.RAZORPAY:
    raise APIValidationError('Payment options are no longer available for this order.')
   previous_payment=o.payments.order_by('-created','-pk').first()
   if not previous_payment or previous_payment.state!='Failed':
    raise APIValidationError('A failed payment attempt is required before retrying.')
   if payment_method==Order.PaymentMethod.COD:
    for item in o.items.all():
     updated=Product.objects.filter(pk=item.product_id,active=True,stock__gte=item.quantity).update(stock=F('stock')-item.quantity)
     if not updated: raise APIValidationError(f'Insufficient stock: {item.product.name}')
    o.payment_method=Order.PaymentMethod.COD
    o.save(update_fields=['payment_method'])
    StatusHistory.objects.create(order=o,status=o.status)
    transaction.on_commit(lambda:notify_order_confirmation(o))
   else:
    gateway_order=client().order.create({
     'amount':int(o.total*100),
     'currency':'INR',
     'receipt':str(o.pk),
    })
    payment=Payment.objects.create(order=o,gateway_order=gateway_order['id'])
 except APIValidationError:
  raise
 except Exception as error:
  raise APIValidationError('Payment retry could not be initialized. Try again.') from error
 if payment_method==Order.PaymentMethod.COD:
  return Response({'order':o.pk,'payment_method':payment_method})
 return Response({
  'id':payment.pk,
  'order':o.pk,
  'order_id':gateway_order['id'],
  'amount':int(o.total*100),
  'key':settings.RAZORPAY_KEY_ID,
  'payment_method':payment_method,
 })
@api_view(['POST'])
def verify(r,pk):
 p=get_object_or_404(Payment,pk=pk,order__user=r.user)
 if r.data.get('failed') is True:
  Payment.objects.filter(pk=pk,state='Pending').update(state='Failed');return Response({'message':'Payment unsuccessful'})
 pid=r.data.get('razorpay_payment_id','');sig=r.data.get('razorpay_signature','')
 try:
  c=client();c.utility.verify_payment_signature({'razorpay_order_id':p.gateway_order,'razorpay_payment_id':pid,'razorpay_signature':sig});remote=c.payment.fetch(pid)
  if remote['order_id']!=p.gateway_order or remote['amount']!=int(p.order.total*100) or remote['currency']!='INR' or remote['status']!='captured':raise ValueError()
 except Exception: raise APIValidationError('Payment verification failed')
 with transaction.atomic():
  o=Order.objects.select_for_update().get(pk=p.order_id)
  if o.paid:return Response({'order':o.pk})
  p.gateway_payment=pid
  try:
   with transaction.atomic():
    for i in o.items.all():
     if not Product.objects.filter(pk=i.product_id,stock__gte=i.quantity).update(stock=F('stock')-i.quantity):raise ValueError()
  except ValueError:
   p.state='Review required';p.save();return Response({'detail':'Payment captured; stock unavailable. Contact support.'},status=409)
  p.state='Captured';p.save();o.paid=True;o.save(update_fields=['paid']);StatusHistory.objects.create(order=o,status=o.status)
  transaction.on_commit(lambda:notify_order_confirmation(o))
  transaction.on_commit(lambda:notify_payment_confirmation(o,p))
 return Response({'order':o.pk})
