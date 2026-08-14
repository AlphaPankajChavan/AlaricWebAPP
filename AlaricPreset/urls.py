from django.urls import path
from . import views

urlpatterns = [
    path('custompresetOW1/', views.custompreset_vertix, name='custom_presetOW1'),
    path('custompresetOW2/', views.custompreset_prymus, name="custom_presetOW2"),
    path('presetdata/', views.preset_values, name='preset_data'),
    path('presetlibrary/', views.preset_library, name="preset_library"),
    path('editPresetVertix/<int:presetid>/', views.edit_preset_vertix, name="edit_vertix"),
    path('editPresetPyrmus/<int:presetid>/', views.edit_preset_pyrmus, name="edit_pyrmus"),
    path('deletePreset/<int:presetid>/', views.delete_preset, name="delete_preset"),
    path('addFav/<int:oldid>/', views.add_favpreset, name="add_favPreset"),
    path('syncPresetid/<int:presetid>/', views.update_firmware, name="update_firmware"),
    path('totalPresets/', views.get_total_presets, name="get_total_presets")
]
