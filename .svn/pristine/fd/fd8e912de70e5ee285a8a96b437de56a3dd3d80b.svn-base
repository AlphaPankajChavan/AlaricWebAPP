from django.core.cache import cache
from UserManagement import global_var

def common_view(request):
    """
    view to pass common data into template
    """
    user_img = cache.get("image_path")
    device_type = global_var.device_type
    admin = cache.get("admin")
    return {
        "user_img" : user_img,
        "device_type": device_type,
        "admin" : str(admin)
    }

