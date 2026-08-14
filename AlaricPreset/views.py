"""
Imports:
    - json: Provides functionality for encoding and decoding JSON data.
    - requests: Allows making HTTP requests to external APIs.
    - render, redirect: Django shortcuts used to render templates and handle redirects.
    - JsonResponse: Used to send JSON data as an HTTP response.
    - cache: Django's caching framework, used to store and retrieve session data.
    - csrf_exempt: Django decorator to exempt views from CSRF protection.
    - messages: Django's messaging framework to display one-time messages to users.
    - global_var: Custom module for managing global variables, imported from UserManagement.
    - preset_api: Custom module that contains API functions related to preset operations.
"""
import json
import ast
import logging
import requests
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.core.cache import cache
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from UserManagement import global_var
from . import preset_api

logger = logging.getLogger('custom_logger')

@csrf_exempt
def preset_values(request):
    """
    Handles POST requests to receive and process preset values from the user.
    The received data is used to generate a firmware preset list, which is then 
    stored in a global variable for later use.

    This function performs the following tasks:
    1. Checks the device type (either "vertix" or another type) to determine the number of buttons 
       for the preset configuration.
    2. Processes incoming POST requests containing preset data in JSON format.
    3. Depending on the "edit" field in the received data:
       - If "edit" is '0', it generates a firmware preset list using the `generate_firmware_presetlist` function.
       - If "edit" is '1', it generates an edit list using the `generate_editlist` function.
    4. Updates the global variable `LAST_PRESET` with the generated list.

    Args:
        request (HttpRequest): The HTTP request object, expected to contain JSON data in the body.

    Returns:
        JsonResponse: A JSON response indicating the success or failure of the request, with a status message.

    """
    if global_var.device_type == "vertix":
        num_buttons = 10
    else:
        num_buttons = 13
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            edit = data["edit"]
            logger.info('Received data: %s', data)
            if edit == '0':
                value_list = generate_firmware_presetlist(data["data"], num_buttons)  # for preview
                # logger.info('Generated value list: %s', value_list)
                global_var.LAST_PRESET = value_list
                logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            if edit == '1':
                value_list = generate_editlist(data["data"])
                # logger.info('Generated value list: %s', value_list)
                global_var.LAST_PRESET = value_list
                logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            response = {
                'status': 'success',
                'message': 'Data received successfully'
            }
        except json.JSONDecodeError:
            response = {
                'status': 'error',
                'message': 'Invalid JSON data'
            }
            logger.error('Invalid JSON data: %s', request.body)
    else:
        response = {
            'status': 'error',
            'message': 'Invalid request method'
        }
        logger.error('Invalid request method: %s', request.method)

    return JsonResponse(response)

@csrf_exempt
def preset_library(request):
    """
    Retrieve and display all presets (favorite, default, and user presets)
    for a selected profile. The selected preset is stored in a global variable.

    This function fetches presets based on the selected user profile and device type
    and renders a page displaying the available presets. It also handles the selection 
    of presets via POST requests. Once a preset is selected, it updates global variables 
    and caches the selected preset for future use.

    Args:
        request (HttpRequest): The HTTP request object, which may contain preset selection data 
                                if the request method is POST.

    Returns:
        HttpResponse: Renders the preset library HTML page with context data including:
            - Favorite presets
            - Default presets
            - User presets
            - Work presets
            - Available range for creating new presets
            - Last selected preset ID and mode
            - Device type
    """
    if global_var.loged_user == 0:
        return redirect('login')
    # added to sort selected preset -> old preset -> selected preset transition
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        preset_id = request.POST.get('presetID')
        cache.set("last_presetid", preset_id)
    device_type = global_var.device_type
    select_profile = cache.get("selected_profile")
    try:
        userprofile_id = select_profile["userProfileID"]
    except Exception as error:
        print(f"Error: {error}")
        logger.debug(f"Error - select_profile: {select_profile}")
        return redirect('login')
    device_id = cache.get("device_id")
    logger.info('Device ID: %s', device_id)
    mode = global_var.MODE
    if request.method == "GET":
        if mode == 3:
            global_var.LAST_PRESET = cache.get("lastPreset_game")
        elif mode == 4:
            global_var.LAST_PRESET = cache.get("lastPreset_work")
        
        fav_preset = preset_api.favourite_presetapi(userprofile_id, device_id, "Game")
        my_preset = preset_api.getmy_presetapi(userprofile_id, device_id, "Game")
        def_preset = preset_api.default_presetapi(userprofile_id, device_id, "Game")
        work_preset = preset_api.default_presetapi(userprofile_id, device_id, "Work")
        cache.set("fav_preset", fav_preset)
        cache.set("my_preset", my_preset)
        cache.set("def_preset", def_preset)
        cache.set("work_preset", work_preset)
    else:  # Retrieve cached presets for POST requests
        fav_preset = cache.get("fav_preset")
        my_preset = cache.get("my_preset")
        def_preset = cache.get("def_preset")
        work_preset = cache.get("work_preset")

    if my_preset is not None:
        available_range = range(1, 31 - len(my_preset))
    else:
        available_range = range(1,31)
    logger.info('Favorite preset: %s', fav_preset)
    logger.info('Default preset: %s', def_preset)
    logger.info('My preset: %s', my_preset)
    context = {"favPreset": fav_preset, "defPreset": def_preset,
            "myPreset": my_preset, "device_type":device_type, "mode":mode,
            "work_preset": work_preset, "available_range": available_range,
            "last_presetid": cache.get("last_presetid"), "request_mob": cache.get("request_mob")}
    try:
        aval_preset_names = [preset['presetName'] for preset in my_preset]
        cache.set('aval_preset_names', aval_preset_names)
    except:
        aval_preset_names = []

    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        preset_id = request.POST.get('presetID')
        preset_type = request.POST.get('presetType')
        logger.info('Preset ID: %s, Preset Type: %s', preset_id, preset_type)
        if preset_type == "alaric" and preset_id is not None:
            sel_preset = next((preset for preset in def_preset if preset['presetID'] == int(preset_id)), None)
            logger.info('Selected preset: %s', sel_preset)
            payload = sel_preset["payload"]
            payload = ast.literal_eval(payload)

            strips = payload["strips"]

            combined_list = ["x", "x"]
            combined_list.append(preset_id)
            strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}
            for key in strip_data:
                combined_list.extend(strip_data[key])
            global_var.LAST_PRESET = combined_list
            logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            update_lastpreset(preset_id)
            update_profilesettings("Game")
            cache.set("last_presetid", preset_id)
            cache.set("lastmode", "Game")
            cache.set("lastPreset_game", combined_list)
            global_var.MODE = 3
        elif preset_type == "favorite" and preset_id is not None:
            sel_preset = next((preset for preset in fav_preset if preset['presetID'] == int(preset_id)), None)
            logger.info('Selected preset: %s', sel_preset)
            payload = sel_preset["payload"]
            payload = ast.literal_eval(payload)
            strips = payload["strips"]

            combined_list = ["x", "x"]
            combined_list.append(preset_id)
            strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}

            for key in strip_data:
                combined_list.extend(strip_data[key])
            global_var.LAST_PRESET = combined_list
            logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            update_lastpreset(preset_id)
            update_profilesettings("Game")
            cache.set("last_presetid", preset_id)
            cache.set("lastmode", "Game")
            cache.set("lastPreset_game", combined_list)
            global_var.MODE = 3
        elif preset_type == "mypreset" and preset_id is not None:
            sel_preset = next((preset for preset in my_preset if preset['presetID'] == int(preset_id)), None)
            logger.info('Selected preset: %s', sel_preset)
            payload = sel_preset["payload"]
            payload = ast.literal_eval(payload)
            strips = payload['strips']

            combined_list = ["x", "x"]
            combined_list.append(preset_id)
            strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}
            for key in strip_data:
                combined_list.extend(strip_data[key])
            global_var.LAST_PRESET = combined_list
            logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            update_lastpreset(preset_id)
            update_profilesettings("Game")
            cache.set("last_presetid", preset_id)
            cache.set("lastmode", "Game")
            cache.set("lastPreset_game", combined_list)
            global_var.MODE = 3
        elif preset_type == "work" and preset_id is not None:
            sel_preset = next((preset for preset in work_preset if preset['presetID'] == int(preset_id)), None)
            logger.info('Selected preset: %s', sel_preset)
            payload = sel_preset["payload"]
            payload = ast.literal_eval(payload)

            strips = payload['strips']

            combined_list = ["x", "x"]
            combined_list.append(preset_id)
            strip_data = {key: strips[key] for key in sorted(strips, key=lambda x: int(x[1:]))}

            for key in strip_data:
                combined_list.extend(strip_data[key])
            global_var.LAST_PRESET = combined_list
            logger.info('Updated global LAST_PRESET: %s', global_var.LAST_PRESET)
            update_lastpreset(preset_id)
            update_profilesettings("Work")
            global_var.MODE = 4
            cache.set("last_presetid", preset_id)
            cache.set("lastmode", "Work")
            cache.set("lastPreset_work", combined_list)
    return render(request, 'AlaricPreset/preset-library.html', context)

@csrf_exempt
def custompreset_vertix(request):
    """
    Handle the rendering and updating of custom presets for One Wire 1 (OW1).

    This function processes both GET and POST requests for the custom preset page.
    On GET requests, it renders the custom preset page. On POST requests, it handles
    the updating of a custom preset, including validating the data and sending the
    update request to the custom preset API.

    Args:
        request (HttpRequest): The HTTP request object. It may contain preset data 
                               if it's a POST request for updating a preset.

    Returns:
        HttpResponse: 
            - If the request method is GET, renders the custom preset HTML page for OW1.
            - If the request method is POST, returns a JSON response indicating success 
              or failure of the preset update operation.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    logger.info('Custom preset page for OW1')
    context = {"edit": 0}
    try:
        if request.method == "POST" and request.headers.get('x-requested-with') == 'XMLHttpRequest':
            print("===============", request.POST)
            preset_name = request.POST["presetname"]
            preset_data = request.POST["preset_data"]
            button_data = json.loads(preset_data)
            select_profile = cache.get("selected_profile")
            userprofile_id = select_profile["userProfileID"]
            device_id = cache.get("device_id")
            aval_preset_names = cache.get('aval_preset_names') or []
            if preset_name in aval_preset_names:
                return JsonResponse({'success': False, "message": "Name already Existed !!!"})
            else:
                update_response = custompreset_api(button_data["data"], preset_name, userprofile_id, device_id, 10)
                print("---------------------", update_response)
                if update_response["responseCode"] == 200:
                    logger.info('Preset edited successfully')
                    return JsonResponse({"success": True})
                else:
                    return JsonResponse({'success': False, "message": update_response.get("userMessage")})
    except Exception as error:
        logger.error("---------------------------------------- %s", error)

    return render(request, 'AlaricPreset/custompreset_vertix.html', context)

@csrf_exempt
def custompreset_prymus(request):
    """
    Handle the rendering and updating of custom presets for One Wire 2 (Prymus).

    This function processes both GET and POST requests for the custom preset page.
    On GET requests, it renders the custom preset page for One Wire 2 (Prymus). On POST
    requests, it handles the updating of a custom preset, including validating the data and 
    sending the update request to the custom preset API.

    Args:
        request (HttpRequest): The HTTP request object. It may contain preset data 
                               if it's a POST request for updating a preset.

    Returns:
        HttpResponse: 
            - If the request method is GET, renders the custom preset HTML page for One Wire 2 (Prymus).
            - If the request method is POST, returns a JSON response indicating success 
              or failure of the preset update operation.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    logger.info('Custom preset page for OW2')
    context = {"edit": 0}
    if request.method == "POST" and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        print("===============", request.POST)
        preset_name = request.POST["presetname"]
        preset_data = request.POST["preset_data"]
        button_data = json.loads(preset_data)
        select_profile = cache.get("selected_profile")
        userprofile_id = select_profile["userProfileID"]
        device_id = cache.get("device_id")
        aval_preset_names = cache.get('aval_preset_names') or []
        if preset_name in aval_preset_names:
            return JsonResponse({'success': False, "message": "Name already Existed !!!"})
        else:
            update_response = custompreset_api(button_data["data"], preset_name, userprofile_id, device_id, 13)
            print("---------------------", update_response)
            if update_response["responseCode"] == 200:
                logger.info('Preset edited successfully')
                return JsonResponse({"success": True})
            else:
                return JsonResponse({'success': False, "message": update_response.get("userMessage")})
    return render(request, 'AlaricPreset/custompreset_pyrmus.html', context)

@csrf_exempt
def edit_preset_vertix(request, presetid):
    """
    Handles the preset editing functionality for Vertix device presets.
    This allows the user to edit an existing preset or create a new one.

    Args:
        request (HttpRequest): The HTTP request object containing POST data and headers.
        presetid (int): The ID of the preset to be edited.

    Returns:
        HttpResponse: 
            - If the request is valid and the preset is edited successfully, 
              returns a JsonResponse indicating success.
            - If there's an error while fetching or updating the preset, 
              returns a JsonResponse indicating failure.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    logger.info('Editing preset with ID: %s', presetid)
    context = {"edit": 1, "presetid": presetid}
    num_button = 10
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    preset_name = ''
    try:
        url = global_var.base_url + "/api/Preset/GetPreset/" + str(presetid)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        response = response.json()

        if response["responseCode"] == 200:
            logger.info('selected preset for edit = %s', response)
            payload_str = response["result"]["payload"]
            payload = json.loads(payload_str)
            preset_name = response["result"]["presetName"]

    except requests.RequestException as e:
        messages.error(request, f"Error while fetching preset: {str(e)}")
        logger.error('Error while fetching preset: %s', str(e))
        return redirect("preset_library")
    if "edit" in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        edit_data = request.POST["edit_data"]
        edit_data = json.loads(edit_data)

        payload_button = generateedit_payload(payload, edit_data["data"])
        editpreset_response = edit_preset(preset_name, presetid, payload_button, num_button)
        logger.info("edit preset response = %s", editpreset_response)

        if editpreset_response["responseCode"] == 200:
            logger.info('Preset edited successfully')
            return JsonResponse({"success": True})
        else:
            return JsonResponse({'success': False, "message": editpreset_response.get("userMessage")})
    if "new" in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        preset_name = request.POST["presetname"]
        preset_data = request.POST["new_data"]
        button_data = json.loads(preset_data)
        select_profile = cache.get("selected_profile")
        userprofile_id = select_profile["userProfileID"]
        device_id = cache.get("device_id")
        update_response = custompreset_api(button_data["data"], preset_name, userprofile_id, device_id, 10)
        if update_response["responseCode"] == 200:
            return JsonResponse({'success': True, "message": update_response.get("userMessage")})
        else:
            return JsonResponse({'success': False, "message": update_response.get("userMessage")})
    return render(request, 'AlaricPreset/edit-vertix.html', context)

@csrf_exempt
def edit_preset_pyrmus(request, presetid):
    """
    Handles the preset editing functionality for Vertix device presets.
    This allows the user to edit an existing preset or create a new one.

    Args:
        request (HttpRequest): The HTTP request object containing POST data and headers.
        presetid (int): The ID of the preset to be edited.

    Returns:
        HttpResponse: 
            - If the request is valid and the preset is edited successfully, 
              returns a JsonResponse indicating success.
            - If there's an error while fetching or updating the preset, 
              returns a JsonResponse indicating failure.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    logger.info('Editing preset with ID: %s', presetid)
    context = {"edit": 1, "presetid": presetid}
    num_button = 13
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    preset_name = ''
    try:
        url = global_var.base_url + "/api/Preset/GetPreset/" + str(presetid)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.get(url, headers=headers, data=payload, timeout=20)
        response = response.json()

        if response["responseCode"] == 200:
            logger.info('selected preset for edit = %s', response)
            payload_str = response["result"]["payload"]
            payload = json.loads(payload_str)
            preset_name = response["result"]["presetName"]

    except requests.RequestException as e:
        messages.error(request, f"Error while fetching preset: {str(e)}")
        logger.error('Error while fetching preset: %s', str(e))
        return redirect("preset_library")
    if "edit" in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        edit_data = request.POST["edit_data"]
        edit_data = json.loads(edit_data)

        payload_button = generateedit_payload(payload, edit_data["data"])
        editpreset_response = edit_preset(preset_name, presetid, payload_button, num_button)
        if editpreset_response["responseCode"] == 200:
            logger.info('Preset edited successfully')
            # return redirect("preset_library")
            return JsonResponse({"success": True})
        else:
            return JsonResponse({'success': False, "message": editpreset_response.get("userMessage")})
    if "new" in request.POST and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        preset_name = request.POST["presetname"]
        preset_data = request.POST["new_data"]
        button_data = json.loads(preset_data)
        select_profile = cache.get("selected_profile")
        userprofile_id = select_profile["userProfileID"]
        device_id = cache.get("device_id")
        update_response = custompreset_api(button_data["data"], preset_name, userprofile_id, device_id, 13)
        if update_response["responseCode"] == 200:
            return JsonResponse({'success': True, "message": update_response.get("userMessage")})
        else:
            return JsonResponse({'success': False, "message": update_response.get("userMessage")})
    return render(request, 'AlaricPreset/edit-prymus.html', context)

def delete_preset(request, presetid):
    """
    Handle the deletion of an existing preset. This function allows the user to
    delete a preset based on the preset ID provided.

    Args:
        request (HttpRequest): The HTTP request object containing any required data.
        presetid (int): The ID of the preset to be deleted.

    Returns:
        HttpResponse:
            - If the preset is deleted successfully, it redirects to the preset library page with a success message.
            - If there's an error, it shows an error message and redirects back to the preset library.
    """
    logger.info('Deleting preset with ID: %s', presetid)
    received_data = cache.get("user_data")
    token = received_data['result']["token"]

    try:
        url = global_var.base_url + "/api/Preset/DeletePreset?id=" + str(presetid)
        payload = {}
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.delete(url, headers=headers, data=payload, timeout=20)
        deletepreset_response = json.loads(response.text)
        if deletepreset_response["message"] == "Success":
            logger.info('Preset deleted successfully')
            messages.success(request, 'Deleted preset successfully!')
            # return redirect("preset_library")
            return JsonResponse({"success": True, "id": presetid})
        else:
            error_message = deletepreset_response.get("userMessage", "Error deleting preset")
            messages.error(request, error_message)
            logger.error('Error deleting preset: %s', error_message)
            return JsonResponse({"success": False, "error": error_message})
    except requests.RequestException as e:
        messages.error(request, f"Error while deleting preset: {str(e)}")
        logger.error('Error while deleting preset: %s', str(e))

    # return redirect("preset_library")
    return JsonResponse({"success": False, "error": str(e)})

@csrf_exempt
def add_favpreset(request, oldid):
    """
    Add a preset to the favorite list and update it in the cloud.

    Args:
        request (HttpRequest): The HTTP request object containing necessary data.
        oldid (int): The ID of the preset to be replaced in the favorites list.

    Returns:
        HttpResponse: A response indicating whether the preset was successfully updated 
        or an error occurred. If successful, returns a JSON response. If an error occurs, 
        the user is redirected to the preset library.
    """
    if global_var.loged_user == 0:
        return redirect('login')
    logger.info('Adding preset to favorites: Old ID: %s', oldid)
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    select_profile = cache.get("selected_profile")
    userprofile_id = select_profile["userProfileID"]
    device_id = cache.get("device_id")
    logger.info('Device ID: %s', device_id)
    mode = "Game"
    fav_preset = preset_api.favourite_presetapi(userprofile_id, device_id, mode)
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        newid = request.POST.get('presetID')
        try:
            url = global_var.base_url + "/api/Preset/UpdateFavoratePreset?OldFavouriteID=" + str(newid) + "&NewFavouriteID=" + str(oldid)
            payload = {}
            headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
            response = requests.put(url, headers=headers, data=payload, timeout=20)
            update_preset = json.loads(response.text)
            if update_preset["responseCode"] == 200:
                logger.info('Updated favorite preset successfully')
                return JsonResponse({"success": True})
            else:
                logger.error('Preset not updated')
                return redirect("preset_library")
        except requests.RequestException as e:
            logger.error('Error while updating preset: %s', str(e))
    return render(request, "AlaricPreset/replace_favpreset.html", context={"fav_preset": fav_preset, "oldid": oldid})

def rgb_string_to_list(rgb_string):
    """
    converts RGB values into list.
    Function to convert 'rgb(x, y, z)' to [x, y, z].
    """
    return list(map(int, rgb_string[rgb_string.index('(')+1 : rgb_string.index(')')].split(',')))

def generate_editlist(button_data):
    """
    Updates the `last_preset` with the new data from the provided `button_data`.

    Args:
        button_data (dict): The updated button data, including strip information, RGB values, brightness, effect, and gradient.

    Returns:
        list: The updated `last_preset` list after applying the changes from `button_data`.
    """
    last_preset = global_var.LAST_PRESET
    #logger.info("Updating last_prest with updated data_in: %s", data_in)
    try:
        for strip in button_data['strips']:
            strip_id = strip['stripId']  # e.g., '01'
            start_rgb = strip['colors']['start']
            middle_rgb = strip['colors']['middle']
            end_rgb = strip['colors']['end']
            brightness = strip['brightness']
            effect = strip['effect']
            gradient = '01' if strip['gradient'] else '00'

            # Convert the RGB strings to lists of strings
            start_rgb_list = rgb_string_to_list(start_rgb)  # Example: 'rgb(0, 194, 255)' -> ['000', '194', '255']
            middle_rgb_list = rgb_string_to_list(middle_rgb)  # Convert RGB string to list
            end_rgb_list = rgb_string_to_list(end_rgb)  # Convert RGB string to list

            # Find the index of the strip in last_preset by locating stripId
            for i in range(3, len(last_preset), 13):  # Assuming every 16th element is a stripId
                if last_preset[i] == strip_id:
                    # Update the last_preset in the correct positions
                    last_preset[i + 1:i + 4] = start_rgb_list  # Replace start color
                    last_preset[i + 4:i + 7] = middle_rgb_list  # Replace middle color
                    last_preset[i + 7:i + 10] = end_rgb_list  # Replace end color
                    last_preset[i + 10] = brightness  # Replace brightness
                    last_preset[i + 11] = effect  # Replace effect
                    last_preset[i + 12] = gradient  # Replace gradient
                    break  # Exit the loop once the strip is updated
    except requests.RequestException as e:
        logger.error('Error while generating preset list: %s', str(e))
    return last_preset

def generateedit_payload(payload, button_data):
    """
    Generates the payload for the edited preset to save the updated data on the cloud.

    Args:
        payload (dict): The current payload, which contains the existing preset data.
        button_data (dict): The new button data containing updated information for each strip.
            Expected to include a list of strips with their respective colors, brightness, effect, and gradient.

    Returns:
        dict with updated strips data.
    """
    # Mapping of stripId to payload keys
    print(f"----------------- button_data: {button_data}")
    # strip_map = {f"L{int(strip['stripId'])}": strip['stripId'] for strip in button_data['data']['strips']}

    # Parse button_data to get the relevant information for each strip
    for strip in button_data['strips']:
        strip_id = strip['stripId']  # e.g., '01'
        start_rgb = strip['colors']['start']
        middle_rgb = strip['colors']['middle']
        end_rgb = strip['colors']['end']
        brightness = strip['brightness']
        effect = strip['effect']
        gradient = '01' if strip['gradient'] else '00'

        # Convert the RGB strings to lists of strings
        start_rgb_list = rgb_string_to_list(start_rgb)
        middle_rgb_list = rgb_string_to_list(middle_rgb)
        end_rgb_list = rgb_string_to_list(end_rgb)

        # Create a new list with the updated values
        new_values = [strip_id] + start_rgb_list + middle_rgb_list + end_rgb_list + [brightness, effect, gradient]
        stripid = f'L{int(strip_id)}'
        # Update the corresponding strip in payload
        if stripid in payload['strips']:
            payload['strips'][stripid] = new_values
        else:
            logger.error("Strip ID L{%s} not found in payload", int(strip_id))
    return payload

def generate_firmware_presetlist(button_data, num_buttons):
    """
    Generate a firmware preset list based on the given button data.

    This function takes the data for a set of buttons and converts it into a format
    suitable for use with firmware. The list includes the strip IDs, their associated
    colors, brightness, effects, and gradient values.

    Args:
        button_data (dict): A dictionary containing information about each button and its strips.
                             It must include a 'strips' key with a list of strips, each containing
                             'stripId', 'colors', 'brightness', 'effect', and 'gradient'.
        num_buttons (int): The total number of buttons for which presets should be generated.

    Returns:
        list: A list of values formatted for use in firmware. The list contains the strip ID, 
              RGB color values, brightness, effect, and gradient for each button.
    """
    # logger.info('Generating firmware preset list with button data: %s', button_data)
    values_list = ["x", "x", "x"]

    strips = {strip['stripId']: strip for strip in button_data['strips']}

    for button_index in range(1, num_buttons + 1):
        strip_id = f"{button_index:02}"

        if strip_id in strips:
            data = strips[strip_id]
            colors = [
                rgb_string_to_list(data['colors']['start']),
                rgb_string_to_list(data['colors']['middle']),
                rgb_string_to_list(data['colors']['end'])
            ]
        else:
            # Default values for missing strips
            colors = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
            data = {'brightness': '0', 'effect': '00', 'gradient': False}

        # Add strip ID
        values = [strip_id]

        # Add colors, padded to 3 digits
        for color in colors:
            values.extend([f"{c:03}" for c in color])

        brightness = int(data['brightness'])
        effect = int(data['effect'])
        gradient = 0 if data['gradient'] else 1
        values.extend([f"{brightness:02}", f"{effect:02}", f"{gradient:02}"])

        values_list.extend(values)
    # logger.info('Generated firmware preset list: %s', values_list)
    return values_list

def custompreset_api(button_data, presetname, userprofile_id, device_id, num_buttons):
    """
    Create a custom preset and send it to the cloud for saving.

    This function takes the button data and other necessary parameters, generates
    the corresponding payload for the custom preset, and then sends it to the cloud
    using an API endpoint to store the preset configuration.

    Args:
        button_data (dict): Data representing the configuration of buttons, including
                             their colors, effects, brightness, etc.
        presetname (str): The name of the preset to be created.
        userprofile_id (str): The user profile ID associated with the preset.
        device_id (str): The device ID for which the preset is created.
        num_buttons (int): The number of buttons in the preset.

    Returns:
        dict or str: The response from the API call, typically a JSON object with a status
                     and message. If an exception occurs during the request, an error string
                     is returned.
    """
    logger.info('Creating custom preset with name: %s', presetname)
    logger.info("---------------------------------------------------------------------------------")
    payload_data = generate_payload(button_data, num_buttons)
    logger.info('Generated values dictionary: %s', payload_data)
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    url = global_var.base_url + "/api/Preset/CreatePreset/"
    headers = {'Content-Type': 'application/json',
               'Authorization': 'Bearer ' + token}
    payload_dict = {
        "presetName": presetname,
        "userProfileID": userprofile_id,
        "deviceID": device_id,
        "mode": "Game",
        "payload": json.dumps(payload_data)
    }
    try:
        response = requests.post(url, headers=headers, json=payload_dict, timeout=20)
        logger.info("-=-=-=-==-=-===--=-=-=-=-=-=-=-=-=-=-=-= %s", response)
        logger.info('Custom preset response status code: %d', response.status_code)
        return response.json()
    except Exception as e:
        logger.error('Request exception while creating custom preset: %s', str(e))
        return str(e)

def update_lastpreset(preset_id):
    """
    This API updates the last preset on the cloud by applying a given preset ID.

    Args:
        preset_id (str): The ID of the preset that should be applied as the last preset.

    Returns:
        dict or str: The response from the cloud API if successful, or an error message if the request fails.
    """
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    url = global_var.base_url + "/api/Preset/ApplyPreset?id=" + str(preset_id)
    headers = {'accept': 'text/plain', 'Content-Type': 'application/json',
               'Authorization': 'Bearer ' + token}
    payload = {}
    try:
        response = requests.put(url, headers=headers, json=payload, timeout=20)
        logger.info('Update profile setting = %s', response)
    except requests.exceptions.RequestException as e:
        logger.error('Request exception while creating custom preset: %s', str(e))

def update_profilesettings(mode):
    """
    This API updates user profile settings on the cloud for the current device, including
    preferences for light, system sound, voice control, and speaker settings.

    Args:
        mode (str): The mode of the user profile (e.g., 'Game', 'Movie', etc.).

    Returns:
        dict or str: The response from the cloud API if successful, or an error message if the request fails.
    """
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    selected_profile = cache.get("selected_profile")
    device_id = cache.get("device_id")
    userprofile_id = selected_profile["userProfileID"]
    light = cache.get("light")
    if light == "ON":
        light = "*,17,01,#"
    elif light == "OFF":
        light = "*,17,00,#"
    else:
        light = "*,17,01,#"
    systemsound = cache.get("systemSound")
    if systemsound == "ON":
        systemsound = "*,16,01,#"
    elif systemsound == "OFF":
        systemsound = "*,16,00,#"
    else:
        systemsound = "*,16,01,#"
    voicecontrol = cache.get("voiceControl")
    speaker = cache.get("speaker")
    url = global_var.base_url + "/api/UserProfileSettings/UpdateUserProfileSettings"
    headers = {'accept': 'text/plain', 'Content-Type': 'application/json',
               'Authorization': 'Bearer ' + token}
    payload = {
        "userProfileID": userprofile_id,
        "deviceID": device_id,
        "mode": mode,
        "speaker": speaker,
        "light": light,
        "voiceControl": voicecontrol,
        "systemSound": systemsound
        }
    try:
        response = requests.put(url, headers=headers, json=payload, timeout=20)
        logger.info('Update profile setting = %s', response)
    except requests.exceptions.RequestException as e:
        logger.error('Request exception while upating profile settings preset: %s', str(e))

def edit_preset(preset_name, presetid, edit_data, num_button):
    """
    Save the edited preset data into the cloud for updating the preset with new information.

    Args:
        preset_name (str): The name of the preset to be updated.
        presetid (int): The ID of the preset being edited.
        edit_data (dict): The new data for the preset, typically containing changes to the strips and settings.
        num_button (int): The number of buttons (not currently used in this function but could be useful for future extensions).

    Returns:
        dict: The response from the cloud API, including a success message or an error message in case of failure.
    """
    received_data = cache.get("user_data")
    token = received_data['result']["token"]
    select_profile = cache.get("selected_profile")
    userprofile_id = select_profile["userProfileID"]
    device_id = cache.get("device_id")
    mode = "Game"
    payload_data = json.dumps(edit_data)
    try:
        logger.info('Preset name: %s, Device ID: %s', preset_name, device_id)
        url = global_var.base_url + "/api/Preset/UpdatePreset?id=" + str(presetid)
        payload = {
            "presetID": presetid,
            "presetName": preset_name,
            "userProfileID": userprofile_id,
            "deviceID": device_id,
            "mode": mode,
            "payload": payload_data
        }
        headers = {'Accept': 'text/plain', 'Authorization': 'Bearer ' + token}
        response = requests.put(url, headers=headers, json=payload, timeout=20)
        editpreset_response = json.loads(response.text)
        logger.info('Preset updated successfully: %s', editpreset_response)
        return editpreset_response
    except requests.RequestException as e:
        logger.error('Error while updating preset: %s', str(e))
        editpreset_response = {"error": e}
        return editpreset_response

def generate_payload(button_data, num_button):
    """
    Generates a payload dictionary where each key represents a strip ID (L1, L2, L3, ..., L<num_button>),
    and each value is a list of attributes for that strip, including start, middle, and end colors, 
    brightness, effect, and gradient.

    Args:
        button_data (dict): Data containing information about the strips, including colors, brightness, 
                             effect, and gradient for each strip.
        num_button (int): The number of buttons (or strips) to be processed.

    Returns:
        dict: A dictionary with keys L1, L2, ..., L<num_button> representing the strips and their attributes.
    """
    values_dict = {}
    payload_data = {"strips": values_dict}

    strips = {strip['stripId']: strip for strip in button_data['strips']}

    for button_index in range(1, num_button + 1):
        strip_id = f"{button_index:02}"

        if strip_id in strips:
            data = strips[strip_id]
            colors = [
                rgb_string_to_list(data['colors']['start']),
                rgb_string_to_list(data['colors']['middle']),
                rgb_string_to_list(data['colors']['end'])
            ]
        else:
            # Default values for missing strips
            colors = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
            data = {'brightness': '0', 'effect': '00', 'gradient': False}

        # Add strip ID
        values = [strip_id]

        # # Add colors, padded to 3 digits
        # for color in colors:
        #     values.extend([f"{c:03}" for c in color])

        # Add colors
        for color in colors:
            values.extend([f"{c}" for c in color])

        brightness = int(4)
        effect = int(0)
        gradient = 0 if data['gradient'] else 1
        values.extend([f"{brightness:02}", f"{effect:02}", f"{gradient:02}"])

        # Add to the dictionary with the key L1, L2, ..., L10
        values_dict[f"L{button_index}"] = values
        payload_data = {"strips": values_dict}
    return payload_data

def update_firmware(request, presetid):
    """
    Update the firmware settings for the web app based on the provided preset ID.

    This function checks if the provided preset ID matches the last stored preset ID in the cache.
    If it differs, it updates the profile settings and applies the new preset ID.

    Args:
        request: The HTTP request object containing the necessary data.
        presetid: The ID of the preset to apply.

    Returns:
        JsonResponse: A response indicating the success or failure of the operation.
    """
    preset_id = cache.get("last_presetid")
    if preset_id != presetid:
        cache.set("last_presetid", presetid)
        mode = "Game" if global_var.MODE == 3 else "Work"
        update_profilesettings(mode)
        update_lastpreset(presetid)
    return HttpResponse({"success": True})

def get_total_presets(request):
    # add code to return total presets count
    select_profile = cache.get("selected_profile")
    userprofile_id = select_profile["userProfileID"]
    device_id = cache.get("device_id")
    my_presets = preset_api.getmy_presetapi(userprofile_id, device_id, "Game")
    print(f"my_presets: {my_presets}, length = {len(my_presets)}")
    return JsonResponse({"presets_count": len(my_presets)})
