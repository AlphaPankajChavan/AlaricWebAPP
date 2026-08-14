from django.urls import path
from . import views

urlpatterns = [
    path('', views.login, name="login"),
    path('forgotpassword/', views.forgot_password, name='forgot_password'),
    path('forgotPasswordVerify/', views.forgotpassword_verify, name='forgotpassword_verify'),
    path('resetPassword/', views.reset_password, name='reset_password'),
    path('selectProfile/', views.select_profile, name="select_profile"),
    path('createProfile/', views.create_profile, name="create_profile"),
    path('forgotpin/', views.forgot_pin, name='forgot_pin'),
    path('logout/', views.logout, name="logout"),
    path('notify/', views.notification_client, name="notify_ajax"),
    path('multipleclient/', views.multiple_client, name="multipleclient_firmware")
]
