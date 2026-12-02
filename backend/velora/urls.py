from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView,TokenRefreshView
from shop import api
urlpatterns=[path('admin/',admin.site.urls),path('api/products/',api.catalog),path('api/products/<int:pk>/',api.product),path('api/categories/',api.categories),path('api/site/',api.site),path('api/register/',api.register),path('api/register/verify/',api.verify_registration),path('api/password-reset/request/',api.request_password_reset),path('api/password-reset/verify/',api.confirm_password_reset),path('api/login/',TokenObtainPairView.as_view()),path('api/token/refresh/',TokenRefreshView.as_view()),path('api/contact/',api.contact),path('api/account/',api.account),path('api/orders/<int:pk>/',api.order),path('api/orders/<int:pk>/retry-payment/',api.retry_order_payment),path('api/checkout/',api.checkout),path('api/payments/<int:pk>/verify/',api.verify)]
urlpatterns += [
    path('api/newsletter/', api.subscribe),
    path('api/products/<int:pk>/reviews/', api.submit_review),
    path('api/chat/', api.create_chat_conversation),
    path('api/chat/<uuid:pk>/messages/', api.chat_messages),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
