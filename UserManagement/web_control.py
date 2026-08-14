"""
Filename: web_control.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: thread to control web app & capsense actions
"""

import time
from threading import Thread
from . import global_var
from . import io_expander as ioexp
from . import motor_control
from .mobile_app import (
    get_gradient_list,
    update_led_data,
    reset_led_data,
    get_frame_list,
    apply_white_for_camera
)

GAME_MODE = "03"
WORK_MODE = "04"
PREVIEW_PRESET = "05"

SENSOR_VALUES_CLOSE = "1000"
SENSOR_VALUES_SLIT1 = "0100"
SENSOR_VALUES_SLIT2 = "0010"
SENSOR_VALUES_OPEN  = "0001"


def update_gw_preset(logger):
    """
    Method to update Game/Work preset value from unique preset id
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    try:
        # update GRPreset value only if preset-id matches with favs
        if int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[0][2]:
            global_var.GPRESET = 1
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[1][2]:
            global_var.GPRESET = 2
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[2][2]:
            global_var.GPRESET = 3
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[3][2]:
            global_var.GPRESET = 4
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[4][2]:
            global_var.GPRESET = 5
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[0][2]:
            global_var.WPRESET = 1
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[1][2]:
            global_var.WPRESET = 2
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[2][2]:
            global_var.WPRESET = 3
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[3][2]:
            global_var.WPRESET = 4
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[4][2]:
            global_var.WPRESET = 5
    except Exception as err:
        print(f"Error: {err}")
        logger.error(f"Error: {err}", exc_info=True)


class WebControl(Thread):
    """
    class to control web app & capsense actions
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

    def run(self):
        logger = self.logger
        logger.info("WebControl thread started")

        old_audio_select = global_var.AUDIO_SELECT
        old_sound_enable = global_var.SOUND_ENABLE
        old_lights_on = 0
        old_dev_state = 0
        old_power_on = 0
        old_gpreset = 0
        old_wpreset = 0
        old_mode = 0
        old_last_preset = global_var.LAST_PRESET

        while True:
            try:
                if old_power_on != global_var.POWER_ON:
                    print("Changed POWER_ON/OFF")
                    logger.debug("Changed POWER_ON/OFF")
                    if global_var.POWER_ON:
                        print(f"global_var.mode: {global_var.MODE}")
                        print(f"global_var.LIGHTS_ON {global_var.LIGHTS_ON}")
                        sensors_values = motor_control.get_sensors(logger)
                        if sensors_values == SENSOR_VALUES_OPEN:
                            global_var.DEV_STATE = global_var.STATE_OPEN
                            print(f"global_var.dev_state {global_var.DEV_STATE}")
                        else:
                            global_var.DEV_STATE = global_var.STATE_CLOSE
                            print(f"global_var.dev_state {global_var.DEV_STATE}")
                        motor_control.stop_playback(logger)
                        global_var.PLAY_AUDIO = "POWER_ON"
                        print("web POWER ON")
                        logger.info("POWER ON")
                    else:
                        global_var.DEV_STATE = global_var.STATE_NO
                        motor_control.stop_playback(logger)
                        global_var.PLAY_AUDIO = "POWER_OFF"
                        reset_led_data()
                        global_var.UPDATE = 1
                        if global_var.loged_user or global_var.ACTIVE_SOCKET_CLIENTS > 1:
                            old_last_preset = 0     # restore last preset at next power on
                            old_gpreset = global_var.GPRESET
                            old_wpreset = global_var.WPRESET
                        print("web POWER OFF")
                        logger.info("POWER OFF")

                    global_var.SEND_STATUS = 1
                    old_power_on = global_var.POWER_ON
                    old_mode = global_var.MODE
                    old_gpreset = global_var.GPRESET
                    old_wpreset = global_var.WPRESET
                    print(f"global_var.GPRESET {global_var.GPRESET}")
                    logger.debug(f"global_var.GPRESET {global_var.GPRESET}")
                    print(f"global_var.WPRESET {global_var.WPRESET}")
                    logger.debug(f"global_var.WPRESET {global_var.WPRESET}")

                if old_last_preset != global_var.LAST_PRESET and global_var.POWER_ON:
                    print("Changed LAST_PRESET")
                    logger.debug("Changed LAST_PRESET")
                    print(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                    logger.debug(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                    frame_list = global_var.LAST_PRESET[:]
                    update_led_data(frame_list)
                    global_var.PRESET_ID = frame_list[2]
                    print(f"preset id: {frame_list[2]}")
                    logger.debug(f"preset id: {frame_list[2]}")
                    if global_var.LIGHTS_ON:
                        global_var.UPDATE = 1
                    update_gw_preset(logger)
                    print(global_var.GAME_MODE_PRESETS)
                    print(global_var.WORK_MODE_PRESETS)
                    print(f"global_var.GPRESET {global_var.GPRESET}")
                    print(f"global_var.WPRESET {global_var.WPRESET}")
                    logger.debug(f"global_var.GPRESET {global_var.GPRESET}")
                    logger.debug(f"global_var.WPRESET {global_var.WPRESET}")
                    old_gpreset = global_var.GPRESET
                    old_wpreset = global_var.WPRESET
                    old_mode = global_var.MODE
                    old_dev_state = global_var.DEV_STATE
                    old_last_preset = global_var.LAST_PRESET[:]

                if old_dev_state != global_var.DEV_STATE:
                    print("Changed state")
                    logger.debug("Changed state")
                    if global_var.DEV_STATE == global_var.STATE_OPENING:
                        # global_var.send_status = 1
                        print("web OPEN")
                        logger.info("web OPEN")
                    elif global_var.DEV_STATE == global_var.STATE_CLOSING:
                        per_led_bytes = 12
                        if global_var.LIGHTS_ON == 0:
                            global_var.LED_PATTERN4 = "*04" + "0" * (7 * per_led_bytes) + "#"
                            global_var.LED_PATTERN5 = "*05" + "0" * (7 * per_led_bytes) + "#"
                            global_var.LED_PATTERN9 = "*09" + "0" * (7 * per_led_bytes) + "#"
                            global_var.LED_PATTERN10 = "*10" + "0" * (7 * per_led_bytes) + "#"
                        sensor_values = motor_control.get_sensors(logger)
                        logger.debug(f"Sensors: {sensor_values}")
                        if sensor_values == SENSOR_VALUES_OPEN and \
                        not global_var.BYPASS_OBSTACLE_DETECTION:
                            apply_white_for_camera(logger)
                        if global_var.LIGHTS_ON == 0 or sensor_values == SENSOR_VALUES_OPEN:
                            global_var.UPDATE = 1
                        # global_var.send_status = 1
                        print("web CLOSE")
                        logger.info("web CLOSE")
                    elif global_var.DEV_STATE == global_var.STATE_OPEN:
                        print("Opened !!")
                        logger.debug("Opened !!")

                        timeout = 0
                        while global_var.calibrate_camera == 1:
                            time.sleep(0.1)
                            timeout+=1
                            if timeout >= 40:
                                global_var.calibrate_camera = 1
                                break
                            if global_var.camera_error:
                                print(
                                    f"{global_var.camera_error} - "
                                    f"Error occured during camera calibration"
                                )
                                logger.error(
                                    f"{global_var.camera_error} - "
                                    f"Error occured during camera calibration"
                                )
                                if global_var.camera_error != "CM01":
                                    global_var.camera_error = 0 # clear the error
                                break

                        frame_list = None
                        if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                            frame_list = get_frame_list(logger)
                        else:
                            # mode not game or work ?
                            if not (
                                global_var.MODE == int(GAME_MODE) or
                                global_var.MODE == int(WORK_MODE)
                            ):
                                logger.debug("setting default mode to game")
                                global_var.MODE = int(GAME_MODE)
                            if global_var.MODE == int(GAME_MODE):
                                # game mode valid preset number ?
                                if 0 < global_var.GPRESET <= 5:
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                    logger.debug(f"frame_list {frame_list}")
                                else:
                                    global_var.GPRESET = 1
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                old_gpreset = global_var.GPRESET
                            elif global_var.MODE == int(WORK_MODE):
                                # work mode valid preset number ?
                                if 0 < global_var.WPRESET <= 5:
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                else:
                                    global_var.WPRESET = 1
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                old_wpreset = global_var.WPRESET
                            old_mode = global_var.MODE

                        reset_led_data()
                        if global_var.LIGHTS_ON:
                            update_led_data(frame_list)
                        time.sleep(0.1)
                        global_var.UPDATE = 1

                    elif global_var.DEV_STATE == global_var.STATE_CLOSE:
                        print("Closed !!")
                        logger.debug("Closed !!")

                        frame_list = None
                        if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                            frame_list = get_frame_list(logger)
                        else:
                            # mode not game or work ?
                            if not (
                                global_var.MODE == int(GAME_MODE) or
                                global_var.MODE == int(WORK_MODE)
                            ):
                                global_var.MODE = int(GAME_MODE)
                            if global_var.MODE == int(GAME_MODE):
                                # game mode valid preset number ?
                                if 0 < global_var.GPRESET <= 5:
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                else:
                                    global_var.GPRESET = 1
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                    logger.debug(f"frame_list {frame_list}")
                                old_gpreset = global_var.GPRESET
                            elif global_var.MODE == int(WORK_MODE):
                                # work mode valid preset number ?
                                if 0 < global_var.WPRESET <= 5:
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                else:
                                    global_var.WPRESET = 1
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                old_wpreset = global_var.WPRESET
                            old_mode = global_var.MODE

                        reset_led_data()
                        if global_var.LIGHTS_ON:
                            update_led_data(frame_list)
                        time.sleep(0.1)
                        global_var.UPDATE = 1

                    global_var.SEND_STATUS = 1
                    old_dev_state = global_var.DEV_STATE

                if old_mode != global_var.MODE and global_var.POWER_ON:
                    print("Changed mode")
                    logger.debug("Changed mode")
                    if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                        frame_list = get_frame_list(logger)
                    else:
                        if global_var.MODE == int(GAME_MODE):
                            frame_list = global_var.GAME_MODE_PRESETS[global_var.GPRESET-1][:]
                        else:
                            frame_list = global_var.WORK_MODE_PRESETS[global_var.WPRESET-1][:]
                    print(f"frame_list: {frame_list}")
                    logger.debug(f"frame_list: {frame_list}")
                    reset_led_data()

                    print(f"global_var.dev_state {global_var.DEV_STATE}")
                    if global_var.MODE == int(GAME_MODE):
                        update_led_data(frame_list)
                        old_gpreset = global_var.GPRESET
                        global_var.UPDATE = 1
                        print(f"web SET GAME PRESET {global_var.GPRESET}")
                        logger.info(f"SET GAME PRESET {global_var.GPRESET}")

                    elif global_var.MODE == int(WORK_MODE):
                        update_led_data(frame_list)
                        old_wpreset = global_var.WPRESET
                        global_var.UPDATE = 1
                        print(f"web SET WORK PRESET {global_var.WPRESET}")
                        logger.info(f"SET WORK PRESET {global_var.WPRESET}")

                    global_var.SEND_STATUS = 1
                    old_mode = global_var.MODE

                if old_lights_on != global_var.LIGHTS_ON:
                    print("Changed LIGHTS_ON")
                    logger.debug("Changed LIGHTS_ON")
                    if global_var.LIGHTS_ON == 0:
                        reset_led_data()
                    elif global_var.POWER_ON:
                        if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                            frame_list = get_frame_list(logger)
                        else:
                            if global_var.MODE == int(GAME_MODE):
                                loc = global_var.GPRESET - 1
                                frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                            else:
                                loc = global_var.WPRESET - 1
                                frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                        print(f"frame_list: {frame_list}")
                        logger.debug(f"frame_list: {frame_list}")
                        update_led_data(frame_list)

                    global_var.UPDATE = 1
                    old_lights_on = global_var.LIGHTS_ON

                # capsense favourite presets change
                if (
                    (old_gpreset != global_var.GPRESET or old_wpreset != global_var.WPRESET)
                    and global_var.POWER_ON
                ):
                    print("Changed GPRESET/WPRESET/POWER_ON")
                    logger.debug("Changed GPRESET/WPRESET/POWER_ON")
                    print(f"global_var.GPRESET {global_var.GPRESET}")
                    print(f"global_var.WPRESET {global_var.WPRESET}")
                    logger.debug(f"global_var.GPRESET {global_var.GPRESET}")
                    logger.debug(f"global_var.WPRESET {global_var.WPRESET}")
                    reset_led_data()
                    if global_var.MODE == int(GAME_MODE):
                        frame_list = global_var.GAME_MODE_PRESETS[global_var.GPRESET-1][:]
                        update_led_data(frame_list)
                        global_var.UPDATE = 1
                        print(f"web SET GAME PRESET {global_var.GPRESET}")
                        logger.info(f"SET GAME PRESET {global_var.GPRESET}")

                    elif global_var.MODE == int(WORK_MODE):
                        frame_list = global_var.WORK_MODE_PRESETS[global_var.WPRESET-1][:]
                        update_led_data(frame_list)
                        global_var.UPDATE = 1
                        print(f"web SET WORK PRESET {global_var.WPRESET}")
                        logger.info(f"SET WORK PRESET {global_var.WPRESET}")
                    old_gpreset = global_var.GPRESET
                    old_wpreset = global_var.WPRESET

                # speaker control
                if old_audio_select != global_var.AUDIO_SELECT:
                    print("Changed AUDIO_SELECT")
                    logger.debug("Changed AUDIO_SELECT")
                    print(f"user audio selection - {global_var.AUDIO_SELECT}")
                    logger.debug(f"user audio selection - {global_var.AUDIO_SELECT}")
                    if global_var.AUDIO_SELECT == "":
                        ioexp.disable_audio()
                    elif global_var.AUDIO_SELECT in ["INTERNAL", "EXTERNAL", "BOTH"]:
                        ioexp.enable_bluetooth_audio(global_var.AUDIO_SELECT)
                    old_audio_select = global_var.AUDIO_SELECT

                # audio on/off
                if old_sound_enable != global_var.SOUND_ENABLE:
                    print("Changed SOUND_ENABLE")
                    logger.debug("Changed SOUND_ENABLE")
                    print(f"sound enable - {global_var.SOUND_ENABLE}")
                    logger.debug(f"sound enable - {global_var.SOUND_ENABLE}")
                    if global_var.SOUND_ENABLE:
                        ioexp.enable_bluetooth_audio(global_var.AUDIO_SELECT)
                    else:
                        ioexp.disable_audio()
                    old_sound_enable = global_var.SOUND_ENABLE

                # send obstacle detected feedback to mobile app
                if global_var.SEND_OBSTACLE_RESPONSE == 1:
                    # indication only if lights are on
                    if global_var.LIGHTS_ON:
                        # red color indication
                        colors_rgb = [255,0,0,255,0,0,255,0,0]  # dark red
                        reset_led_data()
                        if global_var.DEV_STATE == global_var.STATE_OPEN:
                            global_var.LED_PATTERN1 = get_gradient_list(colors_rgb, 22, 1, 255)
                            global_var.LED_PATTERN2 = get_gradient_list(colors_rgb, 8, 2, 255)
                            global_var.LED_PATTERN3 = get_gradient_list(colors_rgb, 22, 3, 255)
                            global_var.LED_PATTERN6 = get_gradient_list(colors_rgb, 22, 6, 255)
                            global_var.LED_PATTERN7 = get_gradient_list(colors_rgb, 8, 7, 255)
                            global_var.LED_PATTERN8 = get_gradient_list(colors_rgb, 22, 8, 255)
                        global_var.LED_PATTERN4 = get_gradient_list(colors_rgb, 7, 4, 255)
                        global_var.LED_PATTERN5 = get_gradient_list(colors_rgb, 7, 5, 255)
                        global_var.LED_PATTERN9 = get_gradient_list(colors_rgb, 7, 9, 255)
                        global_var.LED_PATTERN10 = get_gradient_list(colors_rgb, 7, 10, 255)
                        global_var.UPDATE = 1
                    motor_control.stop_playback(logger)
                    # play caution sound for 2 sec
                    global_var.PLAY_AUDIO = "CAUTION"
                    print("Obstacle detected during opening")
                    logger.error("Obstacle detected during opening")
                    time.sleep(2)   # for led indication
                    motor_control.stop_playback(logger)
                    frame_list = None
                    if global_var.LIGHTS_ON:
                        if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                            frame_list = get_frame_list(logger)
                        else:
                            # mode not game or work ?
                            if not (
                                global_var.MODE == int(GAME_MODE) or
                                global_var.MODE == int(WORK_MODE)
                            ):
                                global_var.MODE = int(GAME_MODE)
                            if global_var.MODE == int(GAME_MODE):
                                # game mode valid preset number ?
                                if 0 < global_var.GPRESET <= 5:
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                else:
                                    global_var.GPRESET = 1
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                old_gpreset = global_var.GPRESET
                            elif global_var.MODE == int(WORK_MODE):
                                # work mode valid preset number ?
                                if 0 < global_var.WPRESET <= 5:
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                else:
                                    global_var.WPRESET = 1
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                old_wpreset = global_var.WPRESET
                            old_mode = global_var.MODE
                        update_led_data(frame_list)
                        global_var.UPDATE = 1
                    global_var.SEND_OBSTACLE_RESPONSE = 0

                elif global_var.SEND_OBSTACLE_RESPONSE == 2:
                    # indication only if lights are on
                    if global_var.LIGHTS_ON:
                        # red color indication
                        if global_var.obstacle_present_camera:
                            colors_rgb = [63,5,2,63,5,2,63,5,2]     # light red
                        else:
                            colors_rgb = [255,0,0,255,0,0,255,0,0]  # dark red
                        global_var.OBSTACLE_PRESENT_SENSOR = 0
                        global_var.obstacle_present_camera = 0
                        reset_led_data()
                        if global_var.DEV_STATE == global_var.STATE_OPEN:
                            global_var.LED_PATTERN1 = get_gradient_list(colors_rgb, 22, 1, 255)
                            global_var.LED_PATTERN2 = get_gradient_list(colors_rgb, 8, 2, 255)
                            global_var.LED_PATTERN3 = get_gradient_list(colors_rgb, 22, 3, 255)
                            global_var.LED_PATTERN6 = get_gradient_list(colors_rgb, 22, 6, 255)
                            global_var.LED_PATTERN7 = get_gradient_list(colors_rgb, 8, 7, 255)
                            global_var.LED_PATTERN8 = get_gradient_list(colors_rgb, 22, 8, 255)
                        global_var.LED_PATTERN4 = get_gradient_list(colors_rgb, 7, 4, 255)
                        global_var.LED_PATTERN5 = get_gradient_list(colors_rgb, 7, 5, 255)
                        global_var.LED_PATTERN9 = get_gradient_list(colors_rgb, 7, 9, 255)
                        global_var.LED_PATTERN10 = get_gradient_list(colors_rgb, 7, 10, 255)
                        global_var.UPDATE = 1
                    motor_control.stop_playback(logger)
                    # play caution sound for 2 sec
                    global_var.PLAY_AUDIO = "CAUTION"
                    print("Obstacle detected during closing")
                    logger.error("Obstacle detected during closing")
                    time.sleep(2)   # for led indication
                    motor_control.stop_playback(logger)
                    frame_list = None
                    if global_var.LIGHTS_ON:
                        if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                            frame_list = get_frame_list(logger)
                        else:
                            # mode not game or work ?
                            if not (
                                global_var.MODE == int(GAME_MODE) or
                                global_var.MODE == int(WORK_MODE)
                            ):
                                global_var.MODE = int(GAME_MODE)
                            if global_var.MODE == int(GAME_MODE):
                                # game mode valid preset number ?
                                if 0 < global_var.GPRESET <= 5:
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                else:
                                    global_var.GPRESET = 1
                                    loc = global_var.GPRESET - 1
                                    frame_list = global_var.GAME_MODE_PRESETS[loc][:]
                                old_gpreset = global_var.GPRESET
                            elif global_var.MODE == int(WORK_MODE):
                                # work mode valid preset number ?
                                if 0 < global_var.WPRESET <= 5:
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                else:
                                    global_var.WPRESET = 1
                                    loc = global_var.WPRESET - 1
                                    frame_list = global_var.WORK_MODE_PRESETS[loc][:]
                                old_wpreset = global_var.WPRESET
                            old_mode = global_var.MODE
                        update_led_data(frame_list)
                        global_var.UPDATE = 1
                    global_var.SEND_OBSTACLE_RESPONSE = 0

                time.sleep(0.05)

            except Exception as error:
                logger.info(f"WebControl Thread Error: {error}", exc_info=True)