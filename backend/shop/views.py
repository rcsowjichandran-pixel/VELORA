import logging
import smtplib

from django.shortcuts import render,redirect,get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.models import User
from django import forms
from django.contrib import messages
from django.conf import settings
from django.core.mail import send_mail
from django.core.mail.message import BadHeaderError
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.views.decorators.http import require_POST
from django.http import HttpResponseBadRequest
from .models import *
import razorpay


logger = logging.getLogger(__name__)


def notify(user,subject,body):
 return notify_email(user.email, subject, body)


def notify_email(recipient, subject, body):
 if not recipient:
  EmailLog.objects.create(
   recipient='',
   subject=subject,
   result='Not sent: recipient email address is missing',
  )
  logger.warning('Email notification "%s" was not sent because the user has no email address', subject)
  return False
 sent = 0
 try:
  sent = send_mail(
   subject,
   body,
   settings.DEFAULT_FROM_EMAIL,
   [recipient],
   fail_silently=False,
  )
 except (BadHeaderError, ImproperlyConfigured, OSError, smtplib.SMTPException) as error:
  result = f'Failed: {type(error).__name__}'
  logger.exception('Email notification "%s" could not be sent', subject)
 else:
  result = 'Accepted by configured backend' if sent else 'Not sent by configured backend'
 EmailLog.objects.create(recipient=recipient,subject=subject,result=result)
 return bool(sent)


def notify_registration_confirmation(user):
 return notify(
  user,
  'Welcome to Velora: your account is confirmed',
  f'Hello {user.username},\n\n'
  'Your email has been verified and your Velora account is ready. '
  'You can now sign in and shop with us.',
 )


def notify_order_confirmation(order):
 payment_instructions = (
  '\nPayment method: Cash on delivery. Please pay when your order arrives.'
  if order.payment_method == Order.PaymentMethod.COD else ''
 )
 return notify(
  order.user,
  f'Order confirmation - {order}',
  f'Your order {order} has been confirmed.\n'
  f'Order total: INR {order.total}.{payment_instructions}\n'
  'Thank you for shopping with Velora.',
 )


def notify_payment_confirmation(order, payment):
 payment_reference = f'\nPayment reference: {payment.gateway_payment}' if payment.gateway_payment else ''
 return notify(
  order.user,
  f'Payment confirmation - {order}',
  f'We have received your payment of INR {order.total} for order {order}.'
  f'{payment_reference}',
 )


def notify_order_status(order):
 status_messages = {
  'Order Placed': ('Order status update', 'Your order has been placed.'),
  'Processing': ('Order status update', 'Your order is being processed.'),
  'Shipped': ('Your order has been dispatched', 'Your order has been dispatched and is on its way.'),
  'Out for Delivery': ('Your order is out for delivery', 'Your order is out for delivery.'),
  'Delivered': ('Your order has been delivered', 'Your order has been delivered.'),
 }
 subject, message = status_messages.get(
  order.status,
  ('Order status update', f'Your order status is now: {order.status}.'),
 )
 return notify(
  order.user,
  f'{subject} - {order}',
  f'Update for order {order}: {message}',
 )


def record_order_status(order):
 StatusHistory.objects.create(order=order,status=order.status)
 transaction.on_commit(lambda:notify_order_status(order))


def common(request):
 return {'site':Site.objects.first() or Site(),'cart_count':sum(request.session.get('cart',{}).values())}
def home(r): return render(r,'shop/home.html',{'products':Product.objects.filter(active=True,featured=True),'categories':Category.objects.all()})
def catalog(r):
 p=Product.objects.filter(active=True); q=r.GET.get('q',''); cat=r.GET.get('category','')
 if q:p=p.filter(name__icontains=q)
 if cat.isdigit():p=p.filter(category_id=cat)
 if r.GET.get('sort') in ['price','-price']:p=p.order_by(r.GET['sort'])
 return render(r,'shop/catalog.html',{'products':p,'categories':Category.objects.all()})
def detail(r,pk):return render(r,'shop/detail.html',{'p':get_object_or_404(Product,pk=pk,active=True)})
def categories(r):return render(r,'shop/categories.html',{'categories':Category.objects.all()})
@require_POST
def cart_change(r,pk):
 p=get_object_or_404(Product,pk=pk,active=True); c=r.session.get('cart',{}); k=str(pk)
 try:n=int(r.POST.get('quantity',1))
 except ValueError:return HttpResponseBadRequest('Invalid quantity')
 if r.POST.get('action')=='add':n+=c.get(k,0)
 if n<=0:c.pop(k,None)
 elif n<=p.stock:c[k]=n
 else:messages.error(r,'Requested quantity is unavailable.')
 r.session['cart']=c
 return redirect('checkout' if r.POST.get('buy') else 'cart')
def basket(r):
 c=r.session.get('cart',{}); rows=[(p,c[str(p.pk)],p.price*c[str(p.pk)]) for p in Product.objects.filter(pk__in=c,active=True)];return rows,sum(x[2] for x in rows)
def cart(r):
 rows,total=basket(r);return render(r,'shop/cart.html',{'rows':rows,'total':total})
class Register(UserCreationForm):
 email=forms.EmailField(required=True)
 class Meta: model=User;fields=('username','email','password1','password2')
 def clean_email(self):
  e=self.cleaned_data['email'];
  if User.objects.filter(email__iexact=e).exists():raise forms.ValidationError('Email already registered.')
  return e
def register(r):
 f=Register(r.POST or None)
 if r.method=='POST' and f.is_valid():
  u=f.save();login(r,u);notify_registration_confirmation(u);return redirect('account')
 return render(r,'shop/form.html',{'form':f,'heading':'Create account'})
class AddressForm(forms.Form):
 address=forms.CharField(min_length=10,max_length=1000,widget=forms.Textarea)
def client():return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID,settings.RAZORPAY_KEY_SECRET))
@login_required
def checkout(r):
 rows,total=basket(r); f=AddressForm(r.POST or None)
 if r.method=='POST' and f.is_valid():
  if not rows or any(n>p.stock for p,n,_ in rows):messages.error(r,'Cart is empty or stock changed.');return redirect('cart')
  if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:messages.error(r,'Configure Razorpay test credentials first.');return redirect('checkout')
  try:
   with transaction.atomic():
    o=Order.objects.create(user=r.user,address=f.cleaned_data['address'],total=total)
    for p,n,_ in rows:OrderItem.objects.create(order=o,product=p,quantity=n,price=p.price)
    g=client().order.create({'amount':int(total*100),'currency':'INR','receipt':str(o.pk)})
    pay=Payment.objects.create(order=o,gateway_order=g['id'])
   return redirect('pay',pk=pay.pk)
  except Exception:messages.error(r,'Payment initialization failed. Please retry.')
 return render(r,'shop/checkout.html',{'form':f,'rows':rows,'total':total})
@login_required
def pay(r,pk):
 p=get_object_or_404(Payment,pk=pk,order__user=r.user)
 if p.order.paid:return redirect('tracking',pk=p.order_id)
 return render(r,'shop/pay.html',{'payment':p,'key':settings.RAZORPAY_KEY_ID,'amount':int(p.order.total*100)})
@login_required
@require_POST
def verify(r,pk):
 p=get_object_or_404(Payment,pk=pk,order__user=r.user)
 if r.POST.get('failed'):
  if not p.order.paid:p.state='Failed';p.save(update_fields=['state'])
  messages.error(r,'Payment unsuccessful. Retry when ready.');return redirect('pay',pk=pk)
 pid=r.POST.get('razorpay_payment_id','');sig=r.POST.get('razorpay_signature','')
 try:
  c=client();c.utility.verify_payment_signature({'razorpay_order_id':p.gateway_order,'razorpay_payment_id':pid,'razorpay_signature':sig}); remote=c.payment.fetch(pid)
  if remote['order_id']!=p.gateway_order or remote['amount']!=int(p.order.total*100) or remote['currency']!='INR' or remote['status']!='captured':raise ValueError()
 except Exception:return HttpResponseBadRequest('Payment could not be verified.')
 with transaction.atomic():
  o=Order.objects.select_for_update().get(pk=p.order_id)
  if o.paid:return redirect('tracking',pk=o.pk)
  p.gateway_payment=pid
  try:
   with transaction.atomic():
    for item in o.items.all():
     if not Product.objects.filter(pk=item.product_id,stock__gte=item.quantity).update(stock=models.F('stock')-item.quantity):raise ValueError()
  except ValueError:
   p.state='Review required';p.save();messages.error(r,'Payment captured but stock unavailable. Contact support for resolution.');return redirect('account')
  p.state='Captured';p.save();o.paid=True;o.save(update_fields=['paid']);StatusHistory.objects.create(order=o,status=o.status)
  transaction.on_commit(lambda:notify_order_confirmation(o))
  transaction.on_commit(lambda:notify_payment_confirmation(o,p))
 r.session['cart']={};return redirect('tracking',pk=o.pk)
@login_required
def account(r):return render(r,'shop/account.html',{'orders':Order.objects.filter(user=r.user).order_by('-created')})
@login_required
def tracking(r,pk):return render(r,'shop/tracking.html',{'order':get_object_or_404(Order,pk=pk,user=r.user),'statuses':Order.STATUSES})
class ContactForm(forms.ModelForm):
 class Meta:model=Contact;fields=['name','email','message']
def contact(r):
 f=ContactForm(r.POST or None)
 if r.method=='POST' and f.is_valid():f.save();messages.success(r,'Message received.');return redirect('contact')
 return render(r,'shop/form.html',{'form':f,'heading':'Contact us'})
def content(r,page):
 if page not in ['about','privacy','terms']:return HttpResponseBadRequest('Unknown page')
 return render(r,'shop/content.html',{'heading':{'about':'About us','privacy':'Privacy policy','terms':'Terms & conditions'}[page],'body':getattr(Site.objects.first() or Site(),page)})
