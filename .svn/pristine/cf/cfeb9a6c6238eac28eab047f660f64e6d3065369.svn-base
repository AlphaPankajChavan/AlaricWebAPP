from django.urls import path
from . import views

urlpatterns = [
    path('accountadmin/', views.admin_account, name='admin_account'),
    path('accountuser/', views.user_account, name='user_account'),
    path('soundVertix/', views.sound_vertix, name='sound_vertix'),
    path("soundPrymus/", views.sound_pyrmus, name="sound_prymus"),
    path("deviceVertix/", views.device_vertix, name="device_vertix"),
    path("devicePrymus/", views.device_prymus, name="device_prymus"),
    path("app/", views.app_setting, name='app'),
    path("support/", views.support_setting, name="help_support"),
    path('deleteAccount/', views.delete_account, name="delete_account"),
    path('calibration/', views.calibration_status, name="calibration"),
    path('del_user_profile/', views.del_user_profile, name='del_user_profile'),
    path('thirdpartytools/', views.third_party_view, name='third_party_tools'),
]
