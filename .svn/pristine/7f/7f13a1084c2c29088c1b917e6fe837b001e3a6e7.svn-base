import json
import requests
from django.core.cache import cache
from UserManagement import global_var

def favourite_presetapi(userprofile_id, device_id, mode):
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    try:
        url = global_var.base_url + "/api/Preset/GetFavoratePresets?userProfileID=" + str(userprofile_id) + "&deviceID="+ str(device_id)+" &mode=" + str(mode)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.get(url, headers=headers, data=payload, timeout=20)

        preset = json.loads(response.text)
        favourite_preset = preset["result"]
    except:
        favourite_preset = {}
    return favourite_preset

def default_presetapi(userprofile_id, device_id, mode):
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    try:
        url = global_var.base_url + "/api/Preset/GetDefaultPresets?userProfileID=" + str(userprofile_id) + "&deviceID="+ str(device_id)+"&mode=" + str(mode)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        preset = json.loads(response.text)
        print(preset)
        default_preset = preset["result"]
        print(default_preset)
    except:
        default_preset = {}

    return default_preset

def getmy_presetapi(userprofile_id, device_id, mode):
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    try:
        url = global_var.base_url + "/api/Preset/GetMyPresets?userProfileID=" + str(userprofile_id) + "&deviceID="+ str(device_id)+"&mode=" + str(mode)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        preset = json.loads(response.text)
        print(preset)
        my_preset = preset["result"]
        print("TTTTTTTTTTTTTTTTTTTTTTTTTTT")
        print(my_preset)
        # no presets present condition
        if my_preset is None:
            my_preset = {}
    except:
        my_preset = {}
    return my_preset

