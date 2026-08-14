from datetime import datetime
import json, time
import logging
import requests
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.core.cache import cache
from django.views.decorators.csrf import csrf_protect, csrf_exempt
# from django.contrib import messages
from AlaricDashboard import views
from AlaricSetting import encrypt_decrypt
from . import global_var
from . import mobile_app

# Configure logging
logger = logging.getLogger('custom_logger')
response_mob = ''
@csrf_protect
def login(request):
    """
    Handle user login functionality.

    This function performs the following:
    - Clears cache at the start of the login process.
    - Validates if the request is an AJAX POST request.
    - Checks if a user is already logged in to prevent multiple active sessions.
    - Retrieves login credentials (email, password) and the "Remember Me" option from the request.
    - Sends a POST request to an external API endpoint for user authentication.
    - Verifies if the device is registered using the MAC ID and checks active socket client constraints.
    - On successful login:
        - Stores user data in cache.
        - Redirects to the "select_profile" page.
        - Handles cookie settings for "Remember Me" functionality:
            - Stores credentials securely in cookies if "Remember Me" is selected.
            - Removes stored credentials if "Remember Me" is not selected.
    - On failed login:
        - Returns an appropriate error message based on the API response or device registration status.
    - Handles system errors and exceptions gracefully by logging the error and returning a generic error response.
    - Pre-fills login form fields with credentials stored in cookies, if available.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        JsonResponse: For AJAX POST requests, indicating the success or failure of the login process.
        HttpResponse: For GET requests, rendering the login page with pre-filled form data if available.
    """
    cache.clear()
    device_macid = mobile_app.get_device_macid()
    global_var.device_mac_id = device_macid
    logger.info("mac id== %s", device_macid)

    if request.method == "POST" and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        if global_var.loged_user == 1:
            return JsonResponse({'success': False, "message": "Someone logged in"})

        key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
        iv = "vM0zc8m77m0KFQLy"
        login_user_email = request.POST.get('name')
        password = request.POST.get('password')
        login_user_password = encrypt_decrypt.encrypt_data(password, key, iv)
        rememberme = request.POST.get('rememberme') == "true"

        url = global_var.base_url + "/api/Account/Login"
        payload = json.dumps({"emailID": login_user_email, "password": login_user_password})
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain'}
        logger.info('Payload to login = %s', payload)

        try:
            response = requests.post(url, headers=headers, data=payload, timeout=20)
            received_data = response.json()
            print(received_data)
            logger.info('Login response api= %s', received_data)
            if received_data.get("responseCode") == 200:
                devices_list = received_data['result'].get("devicesList", [])
                if devices_list is None:
                    return JsonResponse({'success': False, 'message': "Device is not registered"})

                if any(device["deviceMACID"] == global_var.device_mac_id for device in devices_list):
                    if (global_var.ACTIVE_SOCKET_CLIENTS < 2 and global_var.loged_user == 0):
                        global_var.loged_user = 1
                        logger.info('Login response = %s', received_data["userMessage"])
                        cache.set("user_data", received_data)
                        cache.set("email", login_user_email)

                        # Set cookies if 'Remember Me' is checked
                        response = JsonResponse({'success': True, 'redirect_url': '{% url "select_profile" %}'})
                        if rememberme:
                            response.set_cookie('email', login_user_email, max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                            response.set_cookie('password', password, max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                            response.set_cookie('rememberme_status', 'true', max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                        else:
                            response.delete_cookie('email')
                            response.delete_cookie('password')
                            response.set_cookie('rememberme_status', 'false', max_age=7*24*60*60, secure=True, httponly=True)
                        return response
                    else:
                        global_var.loged_user = 2
                        start_time = time.time()  # Record the start time
                        while time.time() - start_time < 60:
                            response_web = cache.get("response_web")
                            if response_web == 'allow':
                                global_var.loged_user = 1
                                logger.info('Login response = %s', received_data["userMessage"])
                                cache.set("user_data", received_data)
                                cache.set("email", login_user_email)

                                # Set cookies if 'Remember Me' is checked
                                response = JsonResponse({'success': True, 'redirect_url': '{% url "select_profile" %}'})
                                if rememberme:
                                    response.set_cookie('email', login_user_email, max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                                    response.set_cookie('password', password, max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                                    response.set_cookie('rememberme_status', 'true', max_age=7*24*60*60, secure=False, path='/', domain=None, httponly=True)
                                else:
                                    response.delete_cookie('email')
                                    response.delete_cookie('password')
                                    response.set_cookie('rememberme_status', 'false', max_age=7*24*60*60, secure=True, httponly=True)
                                return response
                            elif response_web == 'deny':
                                global_var.loged_user = 0
                                return JsonResponse({'success': False, "message": "Access denied"})
                            time.sleep(1)
                        global_var.loged_user = 0
                        logger.info("Device is not registered for user")
                        return JsonResponse({'success': False, "message": "No response from logged user"})

                else:
                    logger.info("Device is not registered for user")
                    return JsonResponse({'success': False, "message": "Device not registered for this user"})
            else:
                return JsonResponse({'success': False, "message": received_data.get("userMessage", "Login failed")})

        except requests.exceptions.RequestException as e:
            logger.error("Error while logging: %s", str(e))
            return JsonResponse({'success': False, "message": "Network Error!! Please retry after sometime."})

    # Pre-fill credentials if they exist in cookies
    email = request.COOKIES.get('email', '')
    password = request.COOKIES.get('password', '') if request.COOKIES.get('rememberme_status') == 'true' else ''
    rememberme_status = request.COOKIES.get('rememberme_status') == 'true'
    context = {
        'email': email,
        'password': password,
        'rememberme': rememberme_status
    }
    
    return render(request, 'UserManagement/login.html', context)

def forgot_password(request):
    """
    Handle the forgot password functionality by sending an OTP to the user's email.

    This function performs the following:
    - Handles POST requests to initiate the OTP sending process for password reset.
    - Retrieves the email address from the request and calls an external API to send the OTP.
    - Processes the API response to determine success or failure:
        - If the OTP is successfully sent, returns a success response.
        - If the API indicates the user account is not found, returns an appropriate error message.
        - For any other failure, returns the error message from the API.
    - Handles system errors and exceptions gracefully by logging the error and returning a generic error response.
    - For non-POST requests, renders the "Forgot Password" page.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        JsonResponse: For POST requests, indicating the success or failure of the OTP sending process.
    """
    if request.method == "POST":
        email = request.POST['email']
        url = global_var.base_url + "/api/UserAccount/SendOTPForForgotPassword?emailID=" + str(email)
        payload = {}
        headers = {'Accept': 'text/plain'}

        try:
            response = requests.post(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)

            if received_data["responseCode"] == 200:
                logger.info('Forget password OTP response = %s', received_data["userMessage"])
                return JsonResponse({'success': True})
            elif received_data["userMessage"] == "User Account not found":
                logger.info('Error in forget password OTP = %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
            else:
                logger.info('Error in forget password OTP = %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
        except requests.exceptions.RequestException as e:
            return JsonResponse({'success': False, 'error': str(e)})
    return render(request, 'UserManagement/forgotPassword.html')

@csrf_protect
def forgotpassword_verify(request):
    """
    Handle the OTP verification process for the forgot password workflow.

    This function performs the following:
    - Handles POST requests to verify the OTP entered by the user.
    - Retrieves the OTP and email address from the request.
    - Sends a GET request to an external API to validate the OTP against the email.
    - Processes the API response to determine success or failure:
        - If the OTP is valid:
            - Logs the success message.
            - Stores the OTP in the cache for further use in the password reset workflow.
            - Returns a success response.
        - If the OTP is invalid:
            - Logs the invalid OTP message.
            - Returns an appropriate error response with the message.
        - For any other failure, logs the error message and returns the error to the user.
    - Handles system errors and exceptions gracefully by logging the error and returning a generic error response.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        JsonResponse: For POST requests, indicating the success or failure of the OTP verification process.
    """
    if request.method == "POST":
        otp = request.POST.get('otp')
        email = request.POST['email']
        payload = {}
        headers = {'Accept': 'text/plain'}
        key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
        iv = "vM0zc8m77m0KFQLy"
        otp = encrypt_decrypt.encrypt_data(otp, key, iv)
        url = global_var.base_url + "/api/OTP/IsValidOTP?emailID=" + str(email) + "&otp=" + str(otp)
        try:
            response = requests.get(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)

            if received_data["responseCode"] == 200:
                logger.info('Forgot password OTP successfully verified')
                cache.set("otp", otp)
                return JsonResponse({'success': True})
            elif received_data["userMessage"] == "Invalid OTP":
                logger.info('Invalid OTP = %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
            else:
                logger.info('Invalid forgot password OTP = %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
        except requests.exceptions.RequestException as e:
            logger.error("Error in verify forgot password OTP=%s", str(e))
    return JsonResponse({'success': False, 'error': "Error Occurred !"})

def reset_password(request):
    """
    Handle the password reset functionality.

    This function performs the following:
    - Retrieves the OTP from the cache and user inputs (email, new password, confirm password) from the request.
    - Constructs a payload with the email, new password, confirm password, and OTP for the API call.
    - Sends a POST request to an external API to reset the user's password.
    - Processes the API response to determine success or failure:
        - If the password is successfully changed:
            - Logs the success message.
            - Returns a success response indicating the password has been reset.
        - If the new password and confirm password do not match:
            - Logs the error message.
            - Returns an error response with the corresponding message.
        - If the password does not meet the strength requirements:
            - Logs the error message.
            - Returns an error response with the corresponding message.
        - For any other failure, logs the error message and returns it to the user.
    - Handles system errors and exceptions gracefully by logging the error and returning a generic error response.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        JsonResponse: For POST requests, indicating the success or failure of the password reset process.
    """
    otp = cache.get("otp")
    if request.method == "POST":
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        email = request.POST.get('email')
        key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
        iv = "vM0zc8m77m0KFQLy"
        new_password = encrypt_decrypt.encrypt_data(new_password, key, iv)
        confirm_password = encrypt_decrypt.encrypt_data(confirm_password, key, iv)
        payload = {"emailID": email, "newPassword": new_password, "confirmPassword": confirm_password, "otp":otp}
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain'}

        url = global_var.base_url + "/api/UserAccount/ChangePasswordWithOTP"
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=20)
            received_data = response.json()
            logger.info(received_data)
            if received_data["responseCode"] == 200:
                logger.info('Password successfully changed')
                # return redirect('login')
                return JsonResponse({'success': True})
            elif received_data["userMessage"] == "New password and Confirm password are not matching.":
                logger.info('Invalid password change: %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
            elif received_data["userMessage"] == "Password is not strong":
                logger.info('Invalid password change: %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
            else:
                logger.info('Invalid password change: %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
        except requests.exceptions.RequestException as e:
            logger.error('Error in change password: %s', e)
    return JsonResponse({'success': False, 'error': "Error Occurred !"})

def logout(request):
    """
    logout from device.
    """
    global_var.loged_user = 0
    cache.clear()
    logger.info("User logged out")
    return redirect('login')

@csrf_protect
def select_profile(request):
    """
    Handle the user profile selection and PIN verification process.

    This function performs the following:
    - Redirects the user to the login page if no user is logged in (`global_var.loged_user == 0`).
    - Retrieves user data from the cache to authenticate and fetch profile information. If data is missing, redirects to the login page.
    - Retrieves the device information associated with the logged-in user and validates it.
    - Fetches the list of profiles linked to the user's device from an external API using the user's token.
    - Displays the available profiles to the user and provides an option to select one.
    - Handles POST requests for profile selection:
        - Verifies the PIN entered by the user against the stored PIN for the selected profile.
        - On successful PIN verification, sets the selected profile in the cache and redirects to the appropriate home page based on the device type.
        - On incorrect PIN entry, displays an error message and allows the user to re-enter the PIN.
    - Handles system errors and exceptions gracefully by logging the error and ensuring the application does not crash.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        HttpResponse: 
        - For GET requests, renders the profile selection page with available profiles.
        - For POST requests:
            - Redirects to the home page on successful profile selection and PIN verification.
            - Renders the profile selection page with an error message on incorrect PIN entry.
    """
    if global_var.loged_user == 0:
        return redirect('login')

    received_data = cache.get("user_data")
    email = cache.get("email")
    if not received_data:
        return redirect('login')

    token = received_data['result'].get("token")
    user_account_id = received_data['result'].get("userAccountID")
    devices_list = received_data['result'].get("devicesList", [])

    context = {}
    profile_data = None

    for device in devices_list:
        if global_var.device_mac_id == device.get("deviceMACID"):
            device_id = device.get("deviceID")
            cache.set("device_id", device_id)
            total_profile = len(device.get("userProfilesList", [])) + 1

            url = f"{global_var.base_url}/api/UserProfile/GetUserProfilesByUserAccountIDAndDeviceID?userAccountID={user_account_id}&deviceID={device_id}"
            headers = {'Accept': 'text/plain', 'Authorization': f'Bearer {token}'}

            try:
                response = requests.get(url, headers=headers, timeout=20)
                profile_data = response.json()
                logger.info("user profiles = %s", profile_data)
                if profile_data.get("responseCode") == 200:
                    new_total_profile = len(profile_data.get('result', []))
                    profile_range = range(1,(5 - new_total_profile))
                    cache.set("profile_list", profile_data)
                    context = {"profile_data": profile_data["result"],
                               "profile_range": profile_range, "email": email}
            except requests.RequestException as e:
                logger.error("Error in fetching device list: %s", e)
            break
    if request.method == "POST":
        profile_id = request.POST['selected_profile']
        profile_list = profile_data["result"]
        profile_pin = profile_list[int(profile_id)-1]["pin"]
        userprofile_id = profile_list[int(profile_id)-1]["userProfileID"]

        if profile_pin is None or profile_pin == '':
            views.user_preset(userprofile_id, device_id)
            cache.set("selected_profile", profile_list[int(profile_id)-1])
            cache.set("image_path", profile_list[int(profile_id)-1]["profilePhoto"])
            cache.set("admin", profile_list[int(profile_id)-1]["isAdmin"])
            if global_var.device_type == "prymus":
                return redirect('home_ow2')
            else:
                return redirect('home_ow1')
        else:
            key = 'Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc'
            iv = 'vM0zc8m77m0KFQLy'
            user_pin = request.POST["pin"]
            profile_pin = encrypt_decrypt.decrypt_data(profile_pin, key, iv)
        print("user---------------", user_pin, profile_pin)
        if user_pin == profile_pin:
            views.user_preset(userprofile_id, device_id)
            cache.set("selected_profile", profile_list[int(profile_id)-1])
            cache.set("image_path", profile_list[int(profile_id)-1]["profilePhoto"])
            cache.set("admin", profile_list[int(profile_id)-1]["isAdmin"])
            if "resetpin" in request.POST:
                return JsonResponse({"success": True})
            else:
                if global_var.device_type == "prymus":
                    return redirect('home_ow2')
                else:
                    return redirect('home_ow1')
        else:
            logger.info("Incorrect pin")
            if "resetpin" in request.POST:
                return JsonResponse({"success": False})
            else:
                return render(request, 'UserManagement/selectProfile.html', {
                    'incorrect_pin': 'Incorrect PIN.',
                    "profile_data": profile_data["result"],
                    "profile_range": profile_range,
                    'profile_id': profile_id  # Passing profile_id back for re-select
                })

    return render(request, 'UserManagement/selectProfile.html', context)

@csrf_protect
def create_profile(request):
    """
    Handle the creation of a new user profile and upload the profile data to the cloud via an API.

    This function performs the following:
    - Redirects the user to the login page if no user is logged in (`global_var.loged_user == 0`).
    - For POST requests:
        - Retrieves user inputs (nickname, birthday, profile PIN, and base64 image data) from the request.
        - Fetches user account information and device ID from the cache.
        - Formats the birthday input into ISO 8601 format for API compatibility.
        - Constructs the payload for the API request, including user account ID, device ID, nickname, formatted date of birth, profile PIN, profile photo, country, and gender.
        - Sends a POST request to an external API to create the profile.
        - Processes the API response to determine success or failure:
            - On success, logs the message and redirects to the profile selection page.
            - On failure, logs the error message and displays it on the profile creation page.
    - Handles system errors and exceptions gracefully by logging the error and rendering an error message on the profile creation page.

    Args:
        request (HttpRequest): The HTTP request object containing user input.

    Returns:
        HttpResponse:
        - For GET requests, renders the profile creation page.
        - For POST requests:
            - Redirects to the profile selection page on successful profile creation.
            - Renders the profile creation page with an error message on failure.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    if request.method == "POST":
        nickname = request.POST['nickname']
        birthday = request.POST['birthday']
        profile_pin = request.POST['profilepin']
        image_url = request.POST['base64Input']
        received_data = cache.get("user_data")
        account_id = received_data['result']["userAccountID"]
        token = received_data['result']["token"]
        device_id = cache.get("device_id")
        date_format = "%Y-%m-%d"
        # Convert the string to a datetime object
        date_object = datetime.strptime(birthday, date_format)
        formatted_date = date_object.strftime("%Y-%m-%dT%H:%M:%S")
        if profile_pin == '' or profile_pin is None:
            profile_pin = ''
        else:
            key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
            iv = "vM0zc8m77m0KFQLy"
            profile_pin = encrypt_decrypt.encrypt_data(profile_pin, key, iv)
        try:
            url = global_var.base_url + "/api/UserProfile/CreateUserProfile"
            payload_dict = {"userAccountID": int(account_id), "deviceID": int(device_id),
                            "nickName": str(nickname), "dob": str(formatted_date), 
                            "pin": str(profile_pin), "profilePhoto": str(image_url),
                            "country": "India", "gender": "Male"}
            payload = json.dumps(payload_dict)
            headers = {'Content-Type': 'application/json',
                       'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
            logger.info('Payload to create user profile = %s', payload)

            response = requests.post(url, headers=headers, data=payload, timeout=20)
            received_data = json.loads(response.text)

            if received_data["responseCode"] == 200:
                logger.info('Profile creation response = %s', received_data["userMessage"])
                return redirect('select_profile')
            else:
                logger.info('Error in profile creation = %s', received_data["userMessage"])
                return render(request, 'UserManagement/profile-creation.html', {
                'message': received_data["userMessage"],
            })

        except requests.RequestException as e:
            logger.error(f"Error while creating profile: {e}")
            return render(request, 'UserManagement/profile-creation.html', {
                'message': e,
            })
    return render(request, 'UserManagement/profile-creation.html')

def forgot_pin(request):
    """
    Sends a request to reset the user's PIN and sends it via email.

    Args:
        request (HttpRequest): The HTTP request object.
        useraccount_id (int or str): The unique identifier of the user's account.
        userprofile_id (int or str): The unique identifier of the user's profile.

    Returns:
        JsonResponse: A JSON response indicating the success or failure of the PIN reset request.
    """
    received_data = cache.get("user_data")
    if not received_data:
        return redirect('login')
    if request.method == "POST":
        token = received_data['result'].get("token")
        useraccount_id = received_data['result'].get("userAccountID")
        profile_data = cache.get("profile_list")
        profile_id = request.POST['selected_profile']
        profile_list = profile_data["result"]
        profile_pin = profile_list[int(profile_id)-1]["pin"]
        userprofile_id = profile_list[int(profile_id)-1]["userProfileID"]
        payload = {}    #{"UserAccountID": useraccount_id, "UserProfileID": userprofile_id}
        headers = {'Content-Type': 'application/json', 'Accept': 'text/plain', 'Authorization': f'Bearer {token}'}

        url = global_var.base_url + "/api/UserProfile/ForgotPINSendToEmail/?UserAccountID=" + str(useraccount_id) +"&UserProfileID="+ str(userprofile_id)
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=20)
            received_data = response.json()
            logger.info("Forgot pin response = %s", received_data)
            if received_data["responseCode"] == 200:
                logger.info('Pin send on emial successfully')
                return JsonResponse({'success': True})
            else:
                logger.info('Invalid password change: %s', received_data["userMessage"])
                return JsonResponse({'success': False, 'error': received_data["userMessage"]})
        except requests.exceptions.RequestException as e:
            logger.error('Error in change password: %s', e)
    return JsonResponse({'success': False, 'error': "Error Occurred !"})

@csrf_exempt
def multiple_client(request):
    """
    Process a client request to control the number of users for a device.

    This view function handles HTTP requests—specifically POST requests containing JSON data—
    to manage client access. It expects a JSON payload with two keys:
      - "request_mob": A value representing the mobile request for access.
      - "response_web": A value representing the web response.

    The function performs the following steps:
      1. Prints the POST data (useful for debugging, noting that request.POST may be empty for JSON requests).
      2. For POST requests:
         - Attempts to parse JSON from the request body.
         - If JSON decoding fails, returns a JSON error response with status code 400.
         - Retrieves "request_mob" and "response_web" from the parsed data.
         - Stores "request_mob" in the cache under the key "request_access" and "response_web" under the key "response_web".
         - If "request_mob" is not provided or falsy, resets the global variable `response_mob` to an empty string.
         - Returns a JSON response containing the current value of `response_mob`.
      3. For non-POST requests, simply returns a JSON response with the current value of `response_mob`.

    Args:
        request (HttpRequest): The HTTP request object, expected to contain JSON data for POST requests.

    Returns:
        JsonResponse: A JSON response with the key "response_mob" reflecting the current state,
                      or an error message if JSON parsing fails.
    """
    # response_mob = cache.get("response_mob")
    global response_mob

    if request.method == "POST":
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError as e:
            return JsonResponse({"error": "Invalid JSON", "details": str(e)}, status=400)

        request_mob_value = data.get('request_mob')
        response_web = data.get("response_web")

        cache.set("request_access", request_mob_value)
        cache.set("response_web", response_web)
        if not request_mob_value:
            response_mob = ''
        return JsonResponse({
            "response_mob": response_mob
        })

    return JsonResponse({
        "response_mob": response_mob
    })

@csrf_exempt
def notification_client(request):
    """
    Handle notification requests and user responses for mobile access.

    For GET requests:
      - Retrieves the current mobile request status from the cache using the key "request_access".
      - Retrieves the logged in user from a global variable.
      - Returns a JSON response with the keys:
          "request_mob": Status of the mobile request.
          "logged_user": The currently logged in user.

    For POST requests:
      - Expects a POST parameter named "response" which should be either "allow" or "deny".
      - Depending on the user's response, updates the cache with the key "response_mob" accordingly.
      - Returns a JSON response with the key "request_mob" reflecting the current mobile request status.

    Args:
        request (HttpRequest): The HTTP request object containing GET or POST data.

    Returns:
        JsonResponse: A JSON response with the notification status and user information.
    """
    request_mob = cache.get("request_access")
    logged_user = global_var.loged_user
    presetid = cache.get("last_presetid")
    mode = global_var.MODE
    global response_mob
    if request.method == "POST":
        user_response = request.POST.get('response')
        print("user=======", user_response)
        if user_response == 'allow':
            response_mob = 'allow'
            cache.set("response_mob", user_response)
        elif user_response == 'deny':
            response_mob = 'deny'
            cache.set("response_mob", user_response)
        return JsonResponse({"request_mob": request_mob})
    return JsonResponse({"request_mob": request_mob, "logged_user": logged_user, "presetid" : presetid, "mode":mode})
