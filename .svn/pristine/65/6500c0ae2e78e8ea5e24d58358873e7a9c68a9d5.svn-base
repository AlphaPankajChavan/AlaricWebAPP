from datetime import datetime
import base64
import os
import json
import logging
import requests
import time
from django.shortcuts import render, redirect
from django.core.cache import cache
from django.views.decorators.csrf import csrf_protect
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from UserManagement import global_var
from AlaricPreset import preset_api
from AlaricPreset.views import update_profilesettings
from AlaricDashboard import views
from . import encrypt_decrypt
import subprocess
from UserManagement.mobile_app import apply_white_for_camera, get_frame_list, update_led_data

logger = logging.getLogger('custom_logger')

# Create your views here.
@csrf_protect
def admin_account(request):
    """
    Handles the admin account settings page for administrators. 

    This view allows admins to:
    1. Change passwords.
    2. Edit profile details such as name, date of birth, gender, and profile picture.
    3. Delete user profiles associated with the account.

    The function:
    - Ensures only logged-in admins can access the settings page.
    - Fetches user profile details and displays them to the admin.
    - Provides functionality to update user profiles, including handling base64 profile images.
    - Allows admins to securely change passwords.
    - Supports deletion of user profiles.
    - Logs actions and errors for monitoring purposes.

    Parameters:
        request (HttpRequest): The HTTP request object containing POST data for profile updates, password changes, and profile deletions.

    Returns:
        HttpResponse or JsonResponse:
            - Redirects to the login page if the admin is not logged in.
            - Renders the admin account settings page with context data.
            - Provides JSON responses for AJAX requests (e.g., password changes).
    """
    if global_var.loged_user == 0:
        return redirect('login')
    login_user = cache.get('login_user')
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    account_name = received_data['result']["name"]
    email_id = received_data['result']["emailID"]
    selected_profile = cache.get("selected_profile")
    profile_id = selected_profile["userProfileID"]
    account_id = selected_profile["userAccountID"]
    device_id = cache.get("device_id")
    dob_data = (selected_profile["dob"]).split("T")
    dob = dob_data[0]
    profile_list = []
    key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
    iv = "vM0zc8m77m0KFQLy"
    try:
        decrypt_pin = encrypt_decrypt.decrypt_data(selected_profile['pin'], key, iv)
    except:
        decrypt_pin = ''
    url = f"{global_var.base_url}/api/UserProfile/GetUserProfilesByUserAccountIDAndDeviceID?userAccountID={account_id}&deviceID={device_id}"
    headers = {'Accept': 'text/plain', 'Authorization': f'Bearer {token}'}
    try:
        response = requests.get(url, headers=headers, timeout=20)
        profile_data = response.json()
        if profile_data.get("responseCode") == 200:
            profile_list = profile_data["result"]
    except requests.RequestException as e:
        logger.error("Error while fetching list of profiles = %s", str(e))
        global_var.loged_user = 0
        cache.clear()
        return redirect('login')
    if 'updateProfile' in request.POST:
        if 'pin' not in request.POST:
            pin = selected_profile['pin']
        else:
            pin = request.POST.get('pin')
            pin = encrypt_decrypt.encrypt_data(pin, key, iv)
        dob = request.POST.get('dob')
        date_format = "%Y-%m-%d"
        # Convert the string to a datetime object
        date_object = datetime.strptime(dob, date_format)
        formatted_date = date_object.strftime("%Y-%m-%dT%H:%M:%S")
        gender = request.POST.get('gender')
        if gender == "Select gender":
            gender = ""
        login_user = request.POST.get('nickname')
        profilephoto = request.POST.get('base64Input')
        if profilephoto is None or profilephoto == '':
            profilephoto_url = cache.get("image_path")
            response = requests.get(profilephoto_url, timeout=20)
            if response.status_code == 200:
                base64_string = base64.b64encode(response.content).decode('utf-8')
                profilephoto = base64_string
        url = global_var.base_url + "/api/UserProfile/UpdateUserProfile?id=" + str(profile_id)
        payload_dict = {"userProfileID": profile_id, "userAccountID": account_id,
                        "deviceID": 0, "profilePhoto": profilephoto,
                        "nickName": login_user, "dob": formatted_date, "pin": pin, 
                        "country": "India", "gender": gender}
        payload = json.dumps(payload_dict)
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain',
                   'Authorization': 'Bearer ' + token}
        try:
            response = requests.put(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)
            logger.info("Response for admin update profile API = %s", received_data)
            if received_data["responseCode"] == 200:
                logger.info("Profile sucessfully updated for admin")
                cache.set("image_path", received_data['result']['profilePhoto'])
                cache.set("selected_profile", received_data['result'])
                return redirect('admin_account')
            else:
                messages.error(request, "Invalid data")
                logger.error("Error while updating profile")
        except requests.RequestException as e:
            logger.error('Error while updating profile: %s', str(e))
        # for change password
    if "changePass" in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        old_password = request.POST.get('old_passwordx')
        new_pass = request.POST.get('new_password')
        conf_pass = request.POST.get('confirm_password')
        old_password = encrypt_decrypt.encrypt_data(old_password, key, iv)
        new_pass = encrypt_decrypt.encrypt_data(new_pass, key, iv)
        conf_pass = encrypt_decrypt.encrypt_data(conf_pass, key, iv)
        url = global_var.base_url + "/api/UserAccount/ChangePasswordWithExistingPassword"
        payload = json.dumps({"emailID": email_id, "oldPassword": old_password, "newPassword": new_pass, "confirmPassword": conf_pass})
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain',
                   'Authorization': 'Bearer ' + token}

        try:
            response = requests.post(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)
            logger.info("Response for change password API = %s", received_data)
            if received_data["responseCode"] == 200:
                logger.info("Password sucessfully changed")
                global_var.loged_user = 0
                return JsonResponse({'success': True, "message": received_data.get("userMessage")})
            else:
                logger.error("Error while updating password = %s", received_data.get("userMessage"))
                return JsonResponse({'success': False, "message": received_data.get("userMessage")})
        except Exception as e:
            logger.error('Error while updating password: %s', str(e))

    context = {'login_user': login_user, "account_name" : account_name,
               "email_id" : email_id, "profile": selected_profile,
               "dob": dob, "profile_list": profile_list, "pin": decrypt_pin}
    return render(request, 'AlaricSetting/settings-accounts-admin.html', context)

@csrf_protect
def user_account(request):
    """
    Handle user account settings for the admin interface. The admin can change the password,
    edit profiles, and delete user profiles.

    This function allows the admin to:
    - View and edit user profile details such as nickname, gender, date of birth, and profile photo.
    - Delete user profiles.

    Args:
        request: The HTTP request object.

    Returns:
        HttpResponse: The rendered HTML page showing account settings, or redirects upon successful actions.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    login_user = cache.get('login_user')
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    account_name = received_data['result']["name"]
    email_id = received_data['result']["emailID"]
    selected_profile = cache.get("selected_profile")
    profile_id = selected_profile["userProfileID"]
    account_id = selected_profile["userAccountID"]
    device_id = cache.get("device_id")
    dob_data = (selected_profile["dob"]).split("T")
    dob = dob_data[0]
    key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
    iv = "vM0zc8m77m0KFQLy"
    decrypt_pin = ''
    logger.info("selected profile = %s", selected_profile)
    logger.info("pin = %s", selected_profile["pin"])
    try:
        decrypt_pin = encrypt_decrypt.decrypt_data(selected_profile['pin'], key, iv)
    except:
        decrypt_pin = ''
    
    if 'saveprofile' in request.POST:
        if 'pin' not in request.POST:
            pin = selected_profile['pin']
        else:
            pin = request.POST.get('pin')
            pin = encrypt_decrypt.encrypt_data(pin, key, iv)
        dob = request.POST.get('dob')
        date_format = "%Y-%m-%d"
        # Convert the string to a datetime object
        date_object = datetime.strptime(dob, date_format)
        formatted_date = date_object.strftime("%Y-%m-%dT%H:%M:%S")
        gender = request.POST.get('gender')
        if gender == "Select gender":
            gender = ""
        login_user = request.POST.get('nickname')
        profilephoto = request.POST.get('base64Input')
        if profilephoto is None or profilephoto == '':
            profilephoto_url = cache.get("image_path")
            response = requests.get(profilephoto_url, timeout=20)
            if response.status_code == 200:
                base64_string = base64.b64encode(response.content).decode('utf-8')
                profilephoto = base64_string
        url = global_var.base_url + "/api/UserProfile/UpdateUserProfile?id=" + str(profile_id)
        payload_dict = {"userProfileID": profile_id, "userAccountID": account_id, 
                        "deviceID": device_id, "profilePhoto": profilephoto,
                        "nickName": login_user, "dob": formatted_date, "pin": pin, 
                        "country": "India", "gender": gender}
        payload = json.dumps(payload_dict)
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain', 
                   'Authorization': 'Bearer ' + token}
        try:
            response = requests.put(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)
            logger.info("Response for user update profile API = %s", received_data)
            if received_data["responseCode"] == 200:
                logger.info("Profile sucessfully updated")
                cache.set("image_path", received_data['result']['profilePhoto'])
                cache.set("selected_profile", received_data['result'])
                return redirect('user_account')
            else:
                messages.error(request, "Invalid data")
        except requests.RequestException as e:
            logger.error('Error while updating profile: %s', str(e))

    if 'delete' in request.POST:
        received_data = delete_profile(profile_id)
        if received_data["responseCode"] == 200:
            logger.info("Profile deleted successfully")
            global_var.loged_user = 0
            cache.clear()
            return redirect('login')
        else:
            logger.error("Error while deleting profile")
        return redirect("login")

    context = {'login_user': login_user, "account_name" : account_name,
               "email_id" : email_id, "profile": selected_profile,
               "dob": dob, "pin": decrypt_pin}
    return render(request, 'AlaricSetting/settings-accounts-subuser.html', context)

def delete_profile(profileid):
    """
    Deletes a user profile from the cloud using an API call.
    
    This function constructs the request to the cloud service, sending the 
    `profileid` to delete the corresponding user profile.
    
    Args:
        profileid (str): The unique identifier of the profile to delete.

    Returns:
        dict: The response data from the cloud service, indicating success or failure.
    """
    received_data = {}
    user_data = cache.get("user_data")
    token = user_data['result']["token"]
    url = global_var.base_url + "/api/UserProfile/DeleteUserProfile?id=" + str(profileid)
    payload = {}
    headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
    try:
        response = requests.delete(url, headers=headers, data=payload, timeout=20)
        received_data = json.loads(response.text)
        print(received_data)
    except requests.RequestException as e:
        logger.error('Error while deleting profile: %s', str(e))
    return received_data

def delete_account(request):
    """
    Deletes the user account from the cloud after confirming the password.
    
    Args:
        request (HttpRequest): The incoming HTTP request containing the user's password.
        
    Returns:
        JsonResponse: A JSON response indicating the success or failure of the operation.
    """
    user_data = cache.get("user_data")
    token = user_data['result']["token"]
    user_accountid = user_data['result']["userAccountID"]
    key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
    iv = "vM0zc8m77m0KFQLy"
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        password = request.POST['password']
        password = encrypt_decrypt.encrypt_data(password, key, iv)
        url = global_var.base_url + "/api/UserAccount/DeleteUserAccount?id=" + str(user_accountid) + "&password=" + str(password)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        try:
            response = requests.delete(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)
            if received_data["responseCode"] == 200:
                logger.info("Account deleted successfully")
                cache.clear()
                global_var.loged_user = 0
                return JsonResponse({"success": True, "message": received_data.get("userMessage")})
                return redirect('login')
            else:
                logger.error("Error while deleting account = %s", received_data.get("userMessage"))
                return JsonResponse({"success": False, "message": received_data.get("userMessage")})
        except requests.RequestException as e:
            logger.error('Error while deleting account: %s', str(e))
            return JsonResponse({"success": False})

def sound_vertix(request):
    """
    sound setting of vertix
    """
    if global_var.loged_user == 0:
        return redirect('login')
    selected_profile = cache.get("selected_profile")
    volume = ''
    last_volume_level = cache.get("speaker")
    print(last_volume_level)
    if last_volume_level == "*,16,01,#":
        vol_level = "low"
    elif last_volume_level == "*,16,02,#":
        vol_level = "medium"
    elif last_volume_level == "*,16,03,#":
        vol_level = "high"
    else:
        vol_level = "high"
        cache.set("speaker", "*,16,03,#")
    context = {"Audio_select":global_var.AUDIO_SELECT, "profile": selected_profile, "volume_level": vol_level}
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        internal = request.POST.get('internal')
        external = request.POST.get('external')
        voice_control = request.POST.get('voice_control')
        volume_level = request.POST.get('volume_level')
        if external == "on" and internal == "off":
            global_var.AUDIO_SELECT = "EXTERNAL"
            # cache.set("speaker", "EXTERNAL")
            logger.info("speeaker external = %s", global_var.AUDIO_SELECT)
        elif external == "off" and internal == "on":
            global_var.AUDIO_SELECT = "INTERNAL"
            # cache.set("speaker", "INTERNAL")
            logger.info("speeaker internal = %s", global_var.AUDIO_SELECT)
        elif external == "on" and internal == "on":
            global_var.AUDIO_SELECT = "BOTH"
            # cache.set("speaker", "BOTH")
            logger.info("speeaker both = %s", global_var.AUDIO_SELECT)
        else:
            global_var.AUDIO_SELECT = ""
            # cache.set("speaker", "")
            logger.info("speeaker not selected = %s", global_var.AUDIO_SELECT)
        if voice_control == "on":
            global_var.ENABLE_VOICE_CMDS = 1
            cache.set("voiceControl", "on")
        elif voice_control == "off":
            global_var.ENABLE_VOICE_CMDS = 0
            cache.set("voiceControl", "off")

        if volume_level == "low" and volume_level != volume:
            # os.system("amixer set 'Master',0 30%")
            subprocess.run(["/usr/bin/amixer", "set", "Master", "30%"])
            cache.set('speaker', '*,16,01,#')
            volume = volume_level
            logger.info("volume set to low")
            update_profilesettings("Game" if global_var.MODE == 3 else "Work")
        elif volume_level == "medium" and volume_level != volume:
            # os.system("amixer set 'Master',0 50%")
            result = subprocess.run(["/usr/bin/amixer", "set", "Master", "50%"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            cache.set('speaker', '*,16,02,#')
            volume = volume_level
            logger.info("volume set to medium")
            update_profilesettings("Game" if global_var.MODE == 3 else "Work")
        elif volume_level == "high" and volume_level != volume:
            subprocess.run(["/usr/bin/amixer", "set", "Master", "80%"])
            # os.system("amixer set 'Master',0 80%")
            cache.set('speaker', '*,16,03,#')
            volume = volume_level
            logger.info("volume set to high")
            update_profilesettings("Game" if global_var.MODE == 3 else "Work")

    return render(request, 'AlaricSetting/settings-sound-vertix.html', context)

def sound_pyrmus(request):
    """
    sound setting for pyrmus system.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    selected_profile = cache.get("selected_profile")
    # context = {"Audio_select":global_var.AUDIO_SELECT, "profile": selected_profile}
    volume = ''
    last_volume_level = cache.get("speaker")
    print(last_volume_level)
    if last_volume_level == "*,16,01,#":
        vol_level = "low"
    elif last_volume_level == "*,16,02,#":
        vol_level = "medium"
    elif last_volume_level == "*,16,03,#":
        vol_level = "high"
    context = {"Audio_select": global_var.AUDIO_SELECT, "profile": selected_profile, "volume_level": vol_level}
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        voice_control = request.POST.get('voice_control')
        volume_level = request.POST.get('volume_level')
        if volume_level == "low" and volume_level != volume:
            os.system("amixer set 'Master',0 30%")
            volume = volume_level
            cache.set("speaker", "*,16,01,#")
            logger.info("volume set to low")
        elif volume_level == "medium" and volume_level != volume:
            os.system("amixer set 'Master',0 50%")
            volume = volume_level
            cache.set("speaker", "*,16,02,#")
            logger.info("volume set to medium")
        elif volume_level == "high" and volume_level != volume:
            os.system("amixer set 'Master',0 80%")
            volume = volume_level
            cache.set("speaker", "*,16,03,#")
            logger.info("volume set to high")
        if voice_control == "on":
            global_var.ENABLE_VOICE_CMDS = 1
            cache.set("voiceControl", "on")
        elif voice_control == "off":
            global_var.ENABLE_VOICE_CMDS = 0
            cache.set("voiceControl", "off")
    return render(request, 'AlaricSetting/settings-sound-pyrmus.html', context)

@csrf_protect
def device_vertix(request):
    """
    Handles factory reset, calibration and device name updates for Prymus devices.

    This function allows users to:
    - Perform a **factory reset** of their device by verifying their password.
    - **Rename** a registered device.

    If the request is an **AJAX POST request**, it processes the factory reset or 
    device renaming request accordingly.

    If the user is not logged in, it redirects to the login page. 
    Otherwise, it fetches the list of registered devices and renders the 
    device settings page.

    Args:
        request (HttpRequest): The HTTP request object containing form data 
        for password verification or device renaming.

    Returns:
        JsonResponse: 
            - `{'success': True}` on successful operation.
            - `{'success': False, 'status': 'error', 'message': 'error message'}` on failure.

        HttpResponse:
            - Renders the `settings-device-prymus.html` template with `device_list` 
              and `profile` data if it's a normal GET request.

    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), it redirects to the login page.

    Logs:
        - Logs **password verification** when performing a factory reset.
        - Logs **payload** for API requests.
        - Logs **factory reset API response**.
        - Logs **errors** when API requests fail.
    """ 
    if global_var.loged_user == 0:
        return redirect('login')
    device_list = get_alldevices()
    state = global_var.DEV_STATE
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    user_accountid = selected_profile["userAccountID"]
    userprofile_id = selected_profile["userProfileID"]
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    print('+++++', global_var.SEND_SENSOR_CALIBRATION_CMD)
    key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
    iv = "vM0zc8m77m0KFQLy"
    if 'password' in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        password = request.POST.get('password')
        logger.info("password==%s", password)
        password = encrypt_decrypt.encrypt_data(password, key, iv)
        url = global_var.base_url + "/api/UserAccount/FactoryReset?UserAccountID=" + str(user_accountid) +"&DeviceID=" + str(device_id) + "&Password=" + str(password)
        payload = {}
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        logger.info('Payload to login = %s', payload)
        try:
            response = requests.post(url, headers=headers, timeout=20)
            received_response = response.json()
            logger.info("Response for factory reset API = %s", received_response)
            if received_response.get("responseCode") == 200:
                logger.info("Factory reset")
                global_var.loged_user = 0
                return JsonResponse({'success': True})
            else:
                return JsonResponse({'success': False,"status": "error", "message": received_response.get("userMessage")})
        except requests.exceptions.RequestException as e:
            logger.error("Error while logging: %s", str(e))
            return JsonResponse({'success': False,"status": "error", "message": "System Error"})
    if 'new_name' in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        device_id = request.POST.get('device_id')
        device_name = request.POST.get('new_name')
        selected_device = next((device for device in device_list["result"] if device['deviceID'] == int(device_id)), None)
        received_response =  update_device(selected_device, device_name, device_id)

        if received_response.get("responseCode") == 200:
            return JsonResponse({'success': True})
        else:
            return JsonResponse({'success': False,"status": "error", "message": received_data.get("userMessage")})
    context = {"device_list": device_list["result"], "profile": selected_profile, "state": state}
    return render(request, 'AlaricSetting/settings-device-vertix.html', context)

@csrf_protect
def device_prymus(request):
    """
    Handles factory reset, calibration and device name updates for Prymus devices.

    This function allows users to:
    - Perform a **factory reset** of their device by verifying their password.
    - **Rename** a registered device.

    If the request is an **AJAX POST request**, it processes the factory reset or 
    device renaming request accordingly.

    If the user is not logged in, it redirects to the login page. 
    Otherwise, it fetches the list of registered devices and renders the 
    device settings page.

    Args:
        request (HttpRequest): The HTTP request object containing form data 
        for password verification or device renaming.

    Returns:
        JsonResponse: 
            - `{'success': True}` on successful operation.
            - `{'success': False, 'status': 'error', 'message': 'error message'}` on failure.

        HttpResponse:
            - Renders the `settings-device-prymus.html` template with `device_list` 
              and `profile` data if it's a normal GET request.

    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), it redirects to the login page.

    Logs:
        - Logs **password verification** when performing a factory reset.
        - Logs **payload** for API requests.
        - Logs **factory reset API response**.
        - Logs **errors** when API requests fail.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    device_list = get_alldevices()
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    user_accountid = selected_profile["userAccountID"]
    userprofile_id = selected_profile["userProfileID"]
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
    iv = "vM0zc8m77m0KFQLy"
    if 'password' in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        password = request.POST.get('password')
        logger.info("password==%s", password)
        password = encrypt_decrypt.encrypt_data(password, key, iv)
        url = global_var.base_url + "/api/UserAccount/FactoryReset?UserAccountID=" + str(user_accountid) +"&DeviceID=" + str(device_id) + "&Password=" + str(password)
        payload = {}
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        logger.info('Payload to login = %s', payload)
        try:
            response = requests.post(url, headers=headers, timeout=20)
            received_response = response.json()
            logger.info("Response for factory reset API = %s", received_response)
            if received_response.get("responseCode") == 200:
                logger.info("Factory reset")
                global_var.loged_user = 0
                return JsonResponse({'success': True})
            else:
                return JsonResponse({'success': False,"status": "error", "message": received_response.get("userMessage")})
        except requests.exceptions.RequestException as e:
            logger.error("Error while logging: %s", str(e))
            return JsonResponse({'success': False,"status": "error", "message": "System Error"})
    if 'new_name' in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        device_id = request.POST.get('device_id')
        device_name = request.POST.get('new_name')
        selected_device = next((device for device in device_list["result"] if device['deviceID'] == int(device_id)), None)
        received_response =  update_device(selected_device, device_name, device_id)

        if received_response.get("responseCode") == 200:
            return JsonResponse({'success': True})
        else:
            return JsonResponse({'success': False,"status": "error", "message": received_data.get("userMessage")})
    context = {"device_list": device_list["result"], "profile": selected_profile}
    return render(request, 'AlaricSetting/settings-device-prymus.html', context)

def app_setting(request):
    """
    This function checks if the user is logged in. If the user is not logged in, 
    it redirects them to the login page. If authenticated, it renders the 
    **App Settings** page, providing relevant information such as the selected profile details.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: Renders the `setting-app.html` template with user profile context.

    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), it redirects to the login page.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    return render(request, 'AlaricSetting/setting-app.html', context={"profile": cache.get("selected_profile"), "software_version": global_var.APPLICATION_VERSION})

def support_setting(request):
    """
    This function checks if the user is logged in. If not, it redirects them to the login page.
    If the user is authenticated, it renders the **Help & Support** settings page, providing 
    relevant information such as the selected profile details.
    Args:
        request (HttpRequest): The HTTP request object.
    Returns:
        HttpResponse: Renders the `setting-help.html` template with user profile context.
    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), it redirects to the login page.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    return render(request, 'AlaricSetting/setting-help.html', context={"profile": cache.get("selected_profile")})

def get_alldevices():
    """
    Retrieves a list of all devices registered to the logged-in user's account.

    This function fetches all devices associated with the user's account ID by making 
    an API request. If the user is not logged in, it redirects them to the login page.

    Returns:
        dict: A dictionary containing the list of registered devices or an empty dictionary 
              if an error occurs.

    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), it redirects to the login page.

    Raises:
        requests.RequestException: If an error occurs while making the API request.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    user_data = cache.get("user_data")
    token = user_data['result']["token"]
    user_accountid = user_data['result']["userAccountID"]
    url = global_var.base_url + "/api/Devices/GetDevicesByUserAccountID?UserAccountID=" + str(user_accountid)
    payload = {}
    headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
    try:
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        device_list = json.loads(response.text)
    except requests.RequestException as e:
        logger.error("Error while fetching list of devices = %s", str(e))
        device_list = {}
    return device_list

def update_device(selected_device, device_name, device_id):
    """
    Sends an API request to update the name of a device.

    This function retrieves the user account ID from the cached selected profile and constructs
    a payload to update the device name using an API call. It sends a `PUT` request to the 
    external API to update the device details.

    Args:
        selected_device (dict): A dictionary containing device details such as:
            - `deviceMACID` (str): The MAC address of the device.
            - `ipAddress` (str): The IP address of the device.
            - `deviceTypeID` (int): The type ID of the device.
        device_name (str): The new name for the device.
        device_id (int or str): The unique identifier of the device to be updated.

    Returns:
        dict: A response dictionary containing:
            - `"responseCode"` (int): HTTP response code (200 for success, 400 for failure).
            - `"error"` (str, optional): Error message if the update fails.

    Raises:
        requests.RequestException: If an error occurs while making the API request.
    """
    selected_profile = cache.get("selected_profile")
    user_accountid = selected_profile["userAccountID"]
    user_data = cache.get("user_data")

    payload_dict = {"deviceID": device_id,"userAccountID": user_accountid,
               "deviceName": device_name, "deviceMACID": selected_device["deviceMACID"],
               "ipAddress": selected_device['ipAddress'],
               "deviceTypeID": selected_device["deviceTypeID"]
               }
    token = user_data['result']["token"]
    url = global_var.base_url + "/api/Devices/UpdateDevice?id=" + str(device_id)
    payload = json.dumps(payload_dict)
    headers = {'Content-Type': 'application/json', 'Accept': 'text/plain',
                'Authorization': 'Bearer ' + token}
    try:
        response = requests.put(url, headers=headers, data=payload, timeout=20)
        received_data = json.loads(response.text)
        return received_data
    except requests.RequestException as e:
        logger.error('Error while updating profile: %s', str(e))
        return {"responseCode": 400, "error": str(e)}

def calibration_status(request):
    """
    Handles calibration status updates for camera and sensor calibration.

    This function checks if the user is logged in and processes calibration requests.
    It updates global variables to start camera or sensor calibration based on the request.
    The function returns the current calibration status in a JSON response.

    Args:
        request (HttpRequest): The HTTP request object containing POST data to trigger calibration.

    Returns:
        JsonResponse: A JSON response containing:
            - "stop_camera" (int): The status of camera calibration (1 if calibration is ongoing).
            - "stop_sensor" (int): The status of sensor calibration (1 if calibration is ongoing).

    Redirects:
        If the user is not logged in (`global_var.loged_user == 0`), redirects to the login page.
    """
    if global_var.loged_user == 0:
        return redirect('login')

    stop_camera = global_var.calibrate_camera
    stop_sensor = global_var.SEND_SENSOR_CALIBRATION_CMD

    print(request.POST)
    cal = request.POST.get('cal')

    # Camera calibration
    if cal == 'camera' and stop_camera == 0:
        apply_white_for_camera(logger)
        global_var.update = 1
        time.sleep(3)
        global_var.calibrate_camera = 1
        print("camera calibration started")
        print("===========", global_var.calibrate_camera)
        logger.info("camera calibration started")

        timeout = 0
        while global_var.calibrate_camera == 1:
            time.sleep(1)
            timeout += 1

            if timeout > 4:
                global_var.calibrate_camera = 0
                print("Timeout during camera calibration")
                break

            if global_var.camera_error:
                global_var.calibrate_camera = 0
                print("Obstacle Present",)
                break

        if not global_var.camera_error:
            frame_list = get_frame_list(logger)
            update_led_data(frame_list)
            global_var.update = 1
            global_var.calibrate_camera = 0
            print("Calibration completed")

    # Sensor calibration
    if cal == 'sensor' and stop_sensor == 0:
        global_var.SEND_SENSOR_CALIBRATION_CMD = 1
        print("sensor calibration started")
        logger.info("sensor calibration started")

    stop_camera = global_var.calibrate_camera
    stop_sensor = global_var.SEND_SENSOR_CALIBRATION_CMD
    print(f"stop_camera {stop_camera}")
    print(f"stop_sensor {stop_sensor}")

    context = {
        "stop_camera": stop_camera,
        "stop_sensor": stop_sensor,
    }
    return JsonResponse(context)


def del_user_profile(request):
    print("Inside Profile")
    try:
        if request.method == "POST":
            check_list = json.loads(request.body)
            profileid = check_list['profile_id']
            print(profileid)
            received_data = delete_profile(profileid)
            if received_data["responseCode"] == 200:
                print("Profile deleted successfully")
            else:
                print("Error while deleting profile")
            return HttpResponse(status=204)
    except Exception as e:
        print("Exception while deleting profile:", str(e))
        return HttpResponse(status=500)

def third_party_view(request):
    return render(request, 'AlaricSetting/setting-thirdparty.html')

