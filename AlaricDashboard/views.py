"""
Imports:
    - json: Provides functionality for encoding and decoding JSON data.
    - requests: Allows making HTTP requests to external APIs.
    - render, redirect: Django shortcuts used to render templates and handle redirects.
    - JsonResponse: Used to send JSON data as an HTTP response.
    - cache: Django's caching framework, used to store and retrieve session data.
    - csrf_exempt: Django decorator to exempt views from CSRF protection.
    - global_var: Custom module for managing global variables, imported from UserManagement.
"""
import json
import ast
import logging
import requests
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.core.cache import cache
from django.views.decorators.csrf import csrf_exempt
from UserManagement import global_var
from AlaricPreset import preset_api
from AlaricPreset import views

logger = logging.getLogger('custom_logger')

def home_vertix(request):
    """
    Renders the home page for the logged-in user, providing the appropriate device 
    settings and preset configurations based on the user's profile and the current mode.
    
    If no user is logged in, the function redirects the user to the login page.
    
    The function performs the following tasks:
    1. Checks if the user is logged in by verifying the global variable `loged_user`.
       If the user is not logged in (i.e., `loged_user == 0`), the user is redirected to the login page.
    2. Retrieves the selected user profile and device information from the cache.
    3. Combines user profile settings and device settings via the `userprofile_setting` function.
       If no combined settings are found, a default preset for "Game" mode is applied.
    4. Depending on the current mode (stored in `global_var.mode`), applies specific presets and stores 
       them in the cache for future use:
       - If the mode is `3` (likely "Game" mode), it stores the game preset and updates the work preset.
       - If the mode is `4` (likely "Work" mode), it stores the work preset and updates the game preset.
    5. Renders the home page with the current mode, device state, and power status, passing these details 
       to the template (`AlaricDashboard/home_vertix.html`).
    
    Args:
        request (HttpRequest): The HTTP request object that represents the user's request.

    Returns:
        HttpResponse: The rendered home page for the logged-in user with the appropriate device state 
        and preset configuration based on the current mode.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    # received_data = cache.get("user_data")
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    userprofile_id = selected_profile["userProfileID"]
    combined_list = userprofile_setting(userprofile_id, device_id)
    print(f"combined_list: {combined_list}")
    if combined_list is None:
        preset_list = applies_preset("Game")
        mode = 3
        global_var.MODE = 3

    light = cache.get('light', "ON")
    sound = cache.get('systemSound', "ON")
    mode = global_var.MODE
    if mode == 3:
        cache.set("lastPreset_game", global_var.LAST_PRESET)
        last_work = applies_preset("Work")
        cache.set("lastPreset_work", last_work)
    elif mode == 4:
        cache.set("lastPreset_work", global_var.LAST_PRESET)
        last_game = applies_preset("Game")
        cache.set("lastPreset_game", last_game)
    context = {"mode": mode, "device_state": global_var.DEV_STATE,
               'power_home': global_var.POWER_ON, 'light': light, 'sound': sound}
    return render(request, 'AlaricDashboard/home_vertix.html', context)

def home_pyrmus(request):
    """
    Renders the home page for the logged-in user(Prymus), providing 
    the appropriate device settings and preset configurations based on the user's profile 
    and the current mode.
    
    If no user is logged in, the function redirects the user to the login page.
    
    The function performs the following tasks:
    1. Checks if the user is logged in by verifying the global variable `loged_user`.
       If the user is not logged in (i.e., `loged_user == 0`), the user is redirected to the login page.
    2. Retrieves the selected user profile and device information from the cache.
    3. Combines user profile settings and device settings via the `userprofile_setting` function.
       If no combined settings are found, a default preset for "Game" mode is applied and 
       the mode is set to `3` (Game mode).
    4. Depending on the current mode (stored in `global_var.mode`), applies specific presets and stores 
       them in the cache for future use:
       - If the mode is `3` (likely "Game" mode), it stores the game preset and updates the work preset.
       - If the mode is `4` (likely "Work" mode), it stores the work preset and updates the game preset.
    5. Renders  the home page (`AlaricDashboard/home_pyrmus.html`) 
       with the current mode, device state, and power status.
    
    Args:
        request (HttpRequest): The HTTP request object that represents the user's request.

    Returns:
        HttpResponse: The rendered second version of the home page for the logged-in user, 
        including the appropriate device state and preset configuration based on the current mode.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    userprofile_id = selected_profile["userProfileID"]
    combined_list = userprofile_setting(userprofile_id, device_id)
    if combined_list is None:
        preset_list = applies_preset("Game")
        mode = 3
        global_var.MODE = 3
    mode = global_var.MODE
    if mode == 3:
        cache.set("lastPreset_game", global_var.LAST_PRESET)
        last_work = applies_preset("Work")
        cache.set("lastPreset_work", last_work)
    elif mode == 4:
        cache.set("lastPreset_work", global_var.LAST_PRESET)
        last_game = applies_preset("Game")
        cache.set("lastPreset_game", last_game)
    context = {"mode": mode, "device_state": global_var.DEV_STATE, 'power_home': global_var.POWER_ON}
    return render(request, 'AlaricDashboard/home_pyrmus.html', context)

@csrf_exempt
def get_state_mode_data(request):
    """
    Handles an Ajax call to share data between the template and the cloud. The function 
    processes various device settings and updates based on the received data from the 
    client. It modifies the state of the device, adjusts the mode, power, brightness, 
    light, and sound, and stores these changes in the cache.

    The function performs the following tasks:
    1. Checks if the user is logged in by verifying the global variable `loged_user`.
       If the user is not logged in, they are redirected to the login page.
    2. Retrieves the device's current state and brightness flag from the cache.
    3. Processes the incoming POST request containing device settings and updates:
       - **Mode**: Switches between "gaming" and "work" modes, updating relevant presets.
       - **Power**: Toggles the power on or off.
       - **State**: Changes the device state to "open" or "close" based on the request.
       - **Brightness**: Adjusts the brightness if it's different from the cached value.
       - **Light**: Toggles the light on or off and updates the LED pattern.
       - **Sound**: Toggles the sound on or off.
    4. Stores updated values in the cache for subsequent use.

    Args:
        request (HttpRequest): The HTTP request object containing the data to be processed.

    Returns:
        JsonResponse: A JSON response indicating success or an error message in case of failure.
            - Success: {"success": True}
            - Error: {'error': 'Invalid JSON data'} if the request body contains invalid JSON.
    """
    if global_var.loged_user == 0:
        redirect_url = '{% url "login" %}'
        return JsonResponse({"success": True, "redirect_url": redirect_url})
    state_flag = cache.get("state_flag", 0)
    state = global_var.DEV_STATE
    if state == 1:
        cache.set('state_flag', 3)
    elif state == 2:
        cache.set('state_flag', 4)
    brightness_flag = cache.get('brightness_flag', 5)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print(f"get_state_mode_data: {data}")
            state = data.get('state')  # Should be either 'open' or 'close'
            mode = data.get('mode')  # Should be either 'gaming' or 'work'
            power = data.get('power')
            light = data.get('light')
            sound = data.get('sound')
            brightness = data.get('brightness')
            # mode- game or work
            if mode == "work" and global_var.MODE == 3:
                global_var.MODE = 4
                preset_list = cache.get("lastPreset_work")
                global_var.LAST_PRESET = preset_list
                cache.set("lastmode", "Work")
                preset_id = preset_list[2]
                views.update_lastpreset(preset_id)
                cache.set("last_presetid", preset_id)
                logger.info("mode changed to work")
            elif mode == "gaming" and global_var.MODE == 4:
                global_var.MODE = 3
                preset_list = cache.get("lastPreset_game")
                global_var.LAST_PRESET = preset_list
                cache.set("lastmode", "Game")
                preset_id = preset_list[2]
                views.update_lastpreset(preset_id)
                cache.set("last_presetid", preset_id)
                logger.info("mode changed to Game")
            # power on or off
            if power == "ON" and global_var.POWER_ON == 0:
                global_var.POWER_ON = 1
            elif power == "OFF" and global_var.POWER_ON == 1:
                global_var.POWER_ON = 0
            # state open or close
            if state == "open" and state_flag != 3 and global_var.DEV_STATE != 1:
                global_var.DEV_STATE = global_var.STATE_OPENING
                cache.set('state_flag', 3)
            elif state == "close" and state_flag != 4 and global_var.DEV_STATE != 2:
                global_var.DEV_STATE = global_var.STATE_CLOSING
                cache.set('state_flag', 4)
            # brightness status
            if str(brightness) != str(brightness_flag):
                change_brightness(brightness)
                brightness_flag = brightness
                cache.set('brightness_flag', brightness)
                brightness_flag = brightness
            # Light on or off
            print(f"get_state_mode_data - light: {light}")
            if light == "ON":
                global_var.LIGHTS_ON = 1
                logger.info("light turned ON")
                cache.set('light', 'ON')
                views.update_profilesettings("Game" if global_var.MODE == 3 else "Work")
            elif light == "OFF":
                global_var.LIGHTS_ON = 0
                cache.set('light', 'OFF')
                logger.info("light turned OFF")
                views.update_profilesettings("Game" if global_var.MODE == 3 else "Work")
            # sound on/off
            if sound == "ON":
                global_var.SOUND_ENABLE = 1
                logger.info("sound turned ON")
                cache.set("systemSound", "ON")
                views.update_profilesettings("Game" if global_var.MODE == 3 else "Work")
            if sound == "OFF":
                global_var.SOUND_ENABLE = 0
                logger.info("sound turned OFF")
                cache.set("systemSound", "OFF")
                views.update_profilesettings("Game" if global_var.MODE == 3 else "Work")
            return JsonResponse({"success": True})

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON data'}, status=400)

    return JsonResponse({"success": True}, status=200)

@csrf_exempt
def post_state_mode(request):
    """
    Handles an Ajax call to share the current device state, mode, and other settings 
    from the cloud to the template. The function retrieves various device parameters 
    and returns them in a JSON response to be displayed or processed by the frontend.

    The function performs the following tasks:
    1. Retrieves the current device state, mode, power status, LED update status, 
       and obstacle presence from global variables and the cache.
    2. Checks the current mode (`check_mode`) and dash mode (`dash_mode`):
       - If the dash mode is "work" and the current mode is "gaming", it updates the preset 
         to the last preset for the work mode.
       - If the dash mode is "game" and the current mode is "work", it updates the preset 
         to the last preset for the game mode.
    3. Prepares a context dictionary containing the current device settings, including:
       - `check_state`: The current state of the device (e.g., open or closed).
       - `update_led`: A flag indicating whether the LED needs to be updated.
       - `state_flag`: The current state flag from the cache.
       - `check_mode`: The current operating mode of the device (e.g., gaming or work).
       - `check_power`: The current power status of the device (on or off).
       - `obstacle`: A flag indicating if an obstacle is detected.
    4. Returns a JSON response containing the context data, which can be used by the frontend 
       to update the UI or perform further actions.

    Args:
        request (HttpRequest): The HTTP request object containing the data from the template.

    Returns:
        JsonResponse: A JSON response containing the current device settings and statuses, 
        including state, mode, power, and obstacle information.
    """
    if global_var.loged_user == 0:
        redirect_url = "{% url 'login' %}"
        return JsonResponse({"success": True, "redirect_url": redirect_url})
    dev_state = global_var.DEV_STATE
    check_mode = global_var.MODE
    power_check = global_var.POWER_ON
    update_led = global_var.UPDATE
    light = global_var.LIGHTS_ON
    sound = global_var.SOUND_ENABLE
    state_flag = cache.get("state_flag", 0)
    send_obstacle_response = global_var.SEND_OBSTACLE_RESPONSE
    print("--------", send_obstacle_response)
    dash_mode = cache.get("dashMode")
    logger.info("mode from firmware = %s", check_mode)
    if dash_mode == "work" and check_mode == 3:
        preset_list = cache.get("lastPreset_work")
        global_var.LAST_PRESET = preset_list
    if dash_mode == "game" and check_mode == 4:
        preset_list = cache.get("lastPreset_game")
        global_var.LAST_PRESET = preset_list
    # leds_updated = global_var.leds_updated
    logger.info("dev state = %s", dev_state)
    context = {"check_state": dev_state, "update_led": update_led,
               "state_flag": state_flag, "check_mode":check_mode,
                "check_power": power_check, "send_obstacle_response": send_obstacle_response,
                "sound": sound, "light": light}
    return JsonResponse(context)

def change_brightness(value):
    """
    Changes the brightness of the device according to the selected range by updating 
    the relevant elements in the `last_preset` based on the provided brightness value.

    This function performs the following tasks:
    1. Retrieves the current `LAST_PRESET` from the global variables, which contains the preset configuration.
    2. If the provided `value` is not `None`, it formats it into a 2-digit string.
    3. Checks if the length of `LAST_PRESET` is either 133 or 172 (indicating a valid preset length).
    4. Updates specific elements in the `LAST_PRESET` (at indices 13, 26, 39, 52, 65, 78, 91, 104, 117, 130) 
       with the new brightness value.

    Args:
        value (int or str): The brightness value to set. It should be within a valid range and is converted 
                            into a 2-digit string before being applied to the preset.
    """
    last_preset = global_var.LAST_PRESET
    element_no = [13, 26, 39, 52, 65, 78, 91, 104, 117, 130]
    if value is not None:
        value = f"{int(value):02}"
        if len(last_preset) == 133 or len(last_preset) == 172:
            for i in range(0, 10):
                last_preset[element_no[i]] = value
        else:
            logger.info(" last preset value is not available to change brightness of LEDs")

# Get list of favourites presets from cloud
def user_preset(userprofile_id, device_id):
    """
    Fetches the user's favorite presets for Game and Work modes from the cloud and 
    updates the global variables for the respective modes. If the favorite preset is 
    unavailable, it falls back to a default preset for the Work mode.

    The function performs the following tasks:
    1. Retrieves the favorite preset for "Game" mode from the cloud using the `favourite_presetapi` method.
    2. If the Game preset is successfully retrieved, it processes the preset using `presetlist_firmware` 
       and updates the global variable `GAME_MODE_PRESETS`.
    3. Retrieves the favorite preset for "Work" mode from the cloud (although it is not used currently).
    4. If the Work preset is successfully retrieved, it processes the preset and updates the global 
       variable `WORK_MODE_PRESETS`. Additionally, it caches the favorite Work preset.
    5. If the Work preset is not available, it falls back to a default preset using `default_presetapi` 
       and updates the global variable `WORK_MODE_PRESETS`.
    6. Handles any `requests.exceptions.RequestException` during the API calls and logs the error 
       message without crashing the application.

    Args:
        userprofile_id (str): The ID of the user profile for which to fetch presets.
        device_id (str): The ID of the device for which to fetch presets.

    Returns:
        None: This function updates global variables `GAME_MODE_PRESETS` and `WORK_MODE_PRESETS` and 
              caches the Work preset.
    """
    favpreset_game = preset_api.favourite_presetapi(userprofile_id, device_id, "Game")
    favpreset_work = preset_api.favourite_presetapi(userprofile_id, device_id, "work") # not needeed now
    try:
        if favpreset_game is not None:
            game_preset = presetlist_firmware(favpreset_game)
            global_var.GAME_MODE_PRESETS = game_preset
    except requests.exceptions.RequestException as e:
        logger.error("Error occurd during fetching fav preset from cloud for game = %s", str(e))
    # Not needed to update preset in global var for work mode
    try:
        if favpreset_work is not None:
            work_preset = presetlist_firmware(favpreset_work)
            global_var.WORK_MODE_PRESETS = work_preset
            cache.set("fav_work", favpreset_work)
        else:
            defpreset_work = preset_api.default_presetapi(userprofile_id, device_id, "Work")
            work_preset = presetlist_firmware(defpreset_work)
            global_var.WORK_MODE_PRESETS = work_preset
    except requests.exceptions.RequestException as e:
        global_var.WORK_MODE_PRESETS = []
        logger.error("Error occurd during fetching fav preset from cloud for work = %s", str(e))

# Create favourite preset list and update it in firmware list
def presetlist_firmware(received_data):
    """
    Generates a list of favorite presets for firmware based on the received data.

    This function processes a list of preset entries, extracts the payload, 
    sorts the strips based on their identifiers, and combines the relevant data 
    into a list format suitable for firmware processing.

    The function performs the following tasks:
    1. Iterates through the `received_data`, which is expected to be a list of preset entries.
    2. For each entry, it extracts the "payload" and evaluates it to a Python dictionary.
    3. Retrieves the "strips" from the payload, which contains the strip data for the preset.
    4. Sorts the strips based on their identifier (e.g., "strip1", "strip2", etc.).
    5. Combines the preset information into a list format, starting with the preset ID.
    6. Appends the sorted strip data to the combined list.
    7. Returns a list of combined preset data, which represents the favorite preset list for firmware.

    If any errors occur during the process (such as issues with the data or API requests),
    the function logs the error and returns an empty preset list.

    Args:
        received_data (list): A list of preset entries, each containing a payload with strip data.

    Returns:
        list: A list of combined preset data formatted for firmware. If an error occurs, an empty list is returned.
    """
    preset_lists = []
    try:
        for entry in received_data:
            # preset_id = entry['id']
            payload = entry["payload"]
            payload = ast.literal_eval(payload)
            strips = payload['strips']

            # Initialize combined list for current preset
            combined_list = ['x', 'x']
            combined_list.append(entry["presetID"])
            strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}

            for key in strip_data:
                combined_list.extend(strip_data[key])
            # combined_list = ['x', 'x', 'x'] + combined_list
            preset_lists.append(combined_list)
        return preset_lists
    except requests.exceptions.RequestException as e:
        logger.error("Error while generating preset list for firmware= %s", str(e))
        return preset_lists

# Get appiled preset list data
def applies_preset(mode):
    """
    Fetches the applied preset for a specific mode (either "Game" or "Work") from the cloud 
    and returns the preset data in a formatted list.

    The function constructs a request URL based on the user's profile and device ID, 
    makes a GET request to the cloud API to retrieve the applied preset, processes the response,
    and returns a list representing the preset. If an error occurs or no preset is found, 
    it returns a default preset for the specified mode.

    The function performs the following tasks:
    1. Retrieves the user's authentication token, selected profile, and device ID from the cache.
    2. Constructs a URL to query the cloud API for the applied preset based on the mode ("Game" or "Work").
    3. Sends a GET request to the cloud API with the appropriate headers and query parameters.
    4. If the response is successful and contains a valid preset:
       - Parses the response, extracts the strips from the payload, and formats the preset data.
       - Returns the formatted preset list.
    5. If the response does not contain a valid preset or the request fails:
       - Returns a default preset for the specified mode (either "Game" or "Work").
    6. Logs any request exceptions that occur during the process.

    Args:
        mode (str): The mode for which to fetch the applied preset. It can either be "Game" or "Work".

    Returns:
        list: A list representing the applied preset, or a default preset if an error occurs or no preset is found.
    """
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    userprofile_id = selected_profile["userProfileID"]
    url = global_var.base_url + "/api/Preset/GetAppliedPreset?UserProfileID="+ str(userprofile_id) +"&deviceID=" + str(device_id) + "&mode=" + str(mode)
    payload = {}
    headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}

    combined_list = []
    try:
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        if response.text:
            received_data = json.loads(response.text)
            if received_data["responseCode"] == 200:
                received_data = received_data["result"]
                payload = received_data["payload"]
                payload = ast.literal_eval(payload)
                strips = payload["strips"]

                # Initialize combined list for current preset
                combined_list = ['x', 'x']
                combined_list.append(received_data["presetID"])

                strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}

                for key in strip_data:
                    combined_list.extend(strip_data[key])
                # global_var.LAST_PRESET = combined_list
                return combined_list
            else:
                if mode == "Game":
                    def_preset = global_var.GAME_MODE_PRESETS
                else:
                    def_preset = global_var.WORK_MODE_PRESETS
                # global_var.LAST_PRESET = def_preset[0]
                combined_list = def_preset[0]
    except requests.exceptions.RequestException as e:
        logger.error('Request exception while last applied preset from cloud: %s', str(e))
        combined_list = []
        # global_var.LAST_PRESET = combined_list
    return combined_list

def userprofile_setting(userprofile_id, device_id):
    """
    Fetches the last applied profile settings for a user from the cloud, including 
    the associated preset, system sound, light, and other preferences.

    The function performs the following tasks:
    1. Constructs a request URL to query the cloud API for the user's profile settings using 
       the provided `userprofile_id` and `device_id`.
    2. Sends a GET request to the cloud API with the user's token and profile information.
    3. If the response is successful and contains the applied preset data:
       - Parses the response to retrieve the mode, applied preset details, and other settings.
       - Sets the application mode (either "Game" or "Work") based on the profile settings.
       - Updates the cache with the applied preset ID, system sound, light settings, voice control, 
         and speaker preferences.
       - Constructs a combined list of preset data, including strip details, and stores it in the global variable `LAST_PRESET`.
    4. If no preset is applied or if the response is not successful, it returns an empty list.
    5. Handles request exceptions and logs any errors that occur during the process.

    Args:
        userprofile_id (str): The ID of the user profile for which to fetch the settings.
        device_id (str): The ID of the device for which to fetch the settings.

    Returns:
        list: A list representing the applied preset and associated settings. If no preset is found or an error occurs, 
              an empty list is returned.
    """
    mode = "Game"
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    url = global_var.base_url + "/api/UserProfileSettings/GetUserProfilesSettings?userProfileID="+ str(userprofile_id) +"&deviceID=" + str(device_id)
    payload = {}
    headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
    combined_list = []
    try:
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        if response.text:
            received_data = json.loads(response.text)
            print(f"last settings: {received_data}")
            if received_data["responseCode"] == 200 and received_data["result"]["appliedPreset"] is not None:
                received_data = received_data["result"]
                mode = received_data["mode"]
                cache.set("lastmode", mode)
                if mode == "Work":
                    global_var.MODE = 4
                else:
                    global_var.MODE = 3

                payload_str = received_data["appliedPreset"]["payload"]
                payload = ast.literal_eval(payload_str)
                strips = payload["strips"]
                cache.set("last_presetid", received_data["appliedPreset"]["presetID"])
                if received_data["systemSound"] == '*,16,01,#':
                    global_var.SOUND_ENABLE = 1
                    cache.set("systemSound", 'ON')
                elif received_data["systemSound"] == '*,16,00,#':
                    global_var.SOUND_ENABLE = 0
                    cache.set("systemSound", 'OFF')
                if received_data["light"] == '*,17,01,#':
                    global_var.LIGHTS_ON = 1
                    cache.set("light", 'ON')
                elif received_data["light"] == '*,17,00,#':
                    global_var.LIGHTS_ON = 0
                    cache.set("light", 'OFF')
                # cache.set("light", received_data["light"])
                # cache.set("systemSound", received_data["systemSound"])
                cache.set("voiceControl", received_data["voiceControl"])
                cache.set("speaker", received_data["speaker"])
                # Initialize combined list for current preset
                combined_list = ['x', 'x']
                combined_list.append(received_data["appliedPreset"]["presetID"])
                strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}

                for key in strip_data:
                    combined_list.extend(strip_data[key])
                global_var.LAST_PRESET = combined_list
                return combined_list
            else:
                combined_list = []
                return combined_list

    except requests.exceptions.RequestException as e:
        logger.error('Request exception while last applied preset from cloud: %s', str(e))
        combined_list = []
    return combined_list
