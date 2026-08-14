from django.urls import path
from . import views

urlpatterns = [
    path('home/Ow1/', views.home_vertix, name='home_ow1'),
    path('userdata', views.get_state_mode_data, name="user_data"),
    path('firmwareData/', views.post_state_mode, name="firmware_data"),
    path('home/Ow2/', views.home_pyrmus, name='home_ow2'),
]
