
def home_without_pin(request, i):
    """
    Renders the home page for the user without requiring a PIN. If no user is logged in, redirects to the login page.
    
    Sets the selected profile based on the given parameter and retrieves relevant user and profile data from cache.

    Args:
        request (HttpRequest): The HTTP request object.
        i (int): Index or identifier for the selected profile.

    Returns:
        HttpResponse: The rendered home page or a redirection to the login page.
    """
    try:
        print("in home")
        if global_var.loged_user == 0:
            return redirect('login')
        received_data = cache.get("user_data")
        account_name = received_data['result']["name"]
        cache.set("selected_profile", i)
        selected_profile = cache.get("selected_profile")

        if selected_profile == "a":
            cache.set('login_user', received_data['result']["adminProfile"]["nickName"])
            image_path = 4
            cache.set("login_user_img", image_path)
            cache.set('isadmin', 1)
            cache.set('profileid', received_data['result']["adminProfile"]["userProfileID"])
        else:
            for d in range(len(received_data['result']["devicesList"])):
                if global_var.device_mac_id == received_data['result']["devicesList"][d]["deviceMACID"]:
                    cache.set('login_user', received_data['result']["devicesList"][d]["userProfilesList"][int(i)]["nickName"])
                    image_path = int(i)
                    cache.set("login_user_img", image_path)
                    cache.set('isadmin', 2)
                    cache.set('profileid', received_data['result']["devicesList"][d]["userProfilesList"][int(selected_profile)]["userProfileID"])
                    break

        login_user = cache.get('login_user')
        if global_var.MODE == 3:
            mode = 1
        elif global_var.MODE == 4:
            mode = 2
        else:
            mode = 0
        context = {'login_user': login_user, "account_name": account_name, "image_path": image_path, "device_mode": mode,
                   "device_state": global_var.DEV_STATE, 'device_power_state': global_var.POWER_ON,
                   'gamecolor': global_var.gamecolor, 'workcolor': global_var.workcolor}
        print('data=', context)
        return render(request, 'AlaricDashboard/home.html', context)
    except:
        print("Error in home_without_pin")


def device_data(request):
    """
    Handles POST requests to retrieve device data including power state, mode, and device state.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: JSON response containing device data.
    """
    try:
        print("In device_data")
        if request.method == "POST":
            print("post requested")
            if global_var.MODE == 3:
                mode = 1
            elif global_var.MODE == 4:
                mode = 2
            else:
                mode = 0
            data = {"device_power_state": global_var.POWER_ON, "device_mode": mode, "device_state": global_var.DEV_STATE}
            print(global_var.POWER_ON)
        return HttpResponse(json.dumps(data), content_type="application/json")
    except:
        print("Error in device_data")


def mode_selector(request):
    """
    Toggles between work mode and game mode and updates global variables accordingly.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: An empty response with HTTP status 204 (No Content).
    """
    global_var.gamecolor = 1
    global_var.workcolor = 1
    if global_var.MODE == 3:
        print("Applying work mode")
        global_var.MODE = 4
        global_var.PRESET = 1
    elif global_var.MODE == 4:
        print("Applying game mode")
        global_var.MODE = 3
        global_var.PRESET = 1

    return HttpResponse(status=204)


def state_selector(request):
    """
    Toggles the device state between open and close, and updates global variables accordingly.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: An empty response with HTTP status 204 (No Content).
    """
    if global_var.DEV_STATE == 1:
        print("Applying close state")
        global_var.gamecolor = 0
        global_var.workcolor = 0
        global_var.DEV_STATE = 2
    elif global_var.DEV_STATE == 2:
        print("Applying open state")
        global_var.DEV_STATE = 1
        global_var.gamecolor = 1
        global_var.workcolor = 1

    return HttpResponse(status=204)


def power_state_selector(request):
    """
    Toggles the power state of the device between ON and OFF, and updates global variables accordingly.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: An empty response with HTTP status 204 (No Content).
    """
    if global_var.POWER_ON == 0:
        print("Turning ON device")
        global_var.POWER_ON = 1
        global_var.MODE = 3
        global_var.DEV_STATE = 1
        global_var.gamecolor = 1
        global_var.PRESET = 1
    elif global_var.POWER_ON == 1:
        print("Turning OFF device")
        global_var.POWER_ON = 0
        global_var.MODE = 0
        global_var.DEV_STATE = 0
        global_var.gamecolor = 0
        global_var.workcolor = 0
        global_var.PRESET = 0
    print('+++++++++++++++++++++', global_var.POWER_ON)
    return HttpResponse(status=204)


def home_color(request):
    """
    Handles POST requests to update the game and work color settings based on the received JSON payload.

    Args:
        request (HttpRequest): The HTTP request object.

    Returns:
        HttpResponse: JSON response containing the updated game and work color settings.
    """
    try:
        if request.method == "POST":
            check_para = json.loads(request.body)
            print(check_para)
            try:
                if 'gamecolor' in check_para.keys():
                    game_color = check_para['gamecolor']
                    if check_para['a'] == 9 and global_var.MODE == 3:
                        global_var.gamecolor = game_color
                        global_var.PRESET = game_color
                        print('----', game_color)

                if 'workcolor' in check_para.keys():
                    work_color = check_para['workcolor']
                    if check_para['a'] == 9 and global_var.MODE == 4:
                        global_var.workcolor = work_color
                        global_var.PRESET = work_color
                        print('++++', work_color)
            except:
                global_var.gamecolor = 1
                global_var.workcolor = 1
        data = {'gamecolor': global_var.gamecolor, 'workcolor': global_var.workcolor}
        print(data)
        return HttpResponse(json.dumps(data), content_type="application/json")
    except:
        print("Error in home_color")