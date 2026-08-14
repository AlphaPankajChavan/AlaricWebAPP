"""
Filename: cap_sense_keypad.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: external capsense serial read thread
"""

import time
from threading import Thread
import serial
import requests
from . import global_var
from . import motor_control

PRESET_URL = "http://0:8000/syncPresetid/"
headers = {'Content-type':'application/json', 'Accept':'text/plain'}

SENSOR_VALUES_CLOSE = "1000"
SENSOR_VALUES_SLIT1 = "0100"
SENSOR_VALUES_SLIT2 = "0010"
SENSOR_VALUES_OPEN  = "0001"
SENSOR_VALUES_INACTIVE = "0000"


def update_web_app_preset(logger):
    """
    This method is called to report changed preset to web app.
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    try:
        resp = requests.get(f"{PRESET_URL}{global_var.PRESET_ID}/", headers=headers, timeout=5)
        print(resp)
        logger.info(resp.text)
    except Exception as err:
        logger.error(f"Unable to update preset id: {err}", exc_info=True)


class CapSenseKeypad(Thread):
    """
    This class is used to read responses sent by external capsense
    controller when any key is pressed.
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

        # Init serial interface
        self.serial_connection = serial.Serial(
            port=global_var.EXT_KEYPAD_SERIAL_PORT,
            baudrate=9600,
            bytesize=serial.EIGHTBITS,
            timeout=0,
            stopbits=serial.STOPBITS_ONE,
            parity=serial.PARITY_NONE)

    def run(self):
        logger = self.logger
        serial_data = ""
        last_pair_trigger_time = 0

        logger.info("CapSenseKeypad read thread started")

        while True:
            try:
                # Read keypad feedback
                response = self.serial_connection.read(4)
                if response:
                    decoded_data = response.decode('UTF-8')
                    if decoded_data != "*OK#":
                        print(f"cap serial: {decoded_data}")    # do not print *OK#
                        logger.debug(f"cap serial: {decoded_data}")

                    start_loc = decoded_data.find("*")
                    try:
                        if decoded_data[start_loc+3] == "#":
                            serial_data = decoded_data[1:3]
                        else:
                            serial_data = ""
                    except Exception as error:
                        print(f"Error: {error}")

                    # check below keys after power on
                    if global_var.POWER_ON:
                        if serial_data == global_var.OPEN_KEY:
                            # no action during opening/closing cycle
                            if global_var.DEV_STATE != global_var.STATE_CLOSING or \
                               global_var.DEV_STATE != global_var.STATE_OPENING:
                                # door already opened ?
                                sensors_values = motor_control.get_sensors(logger)
                                if sensors_values == SENSOR_VALUES_CLOSE:
                                    global_var.DEV_STATE = global_var.STATE_OPENING
                                elif sensors_values == SENSOR_VALUES_OPEN:
                                    print("Already in open state !!")
                                elif sensors_values in (SENSOR_VALUES_SLIT1,
                                SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                    global_var.DEV_STATE = global_var.STATE_OPENING
                                else:
                                    print("Motion feedback sensor fault !!")
                            print("cap OPEN")
                            logger.info("OPEN")

                        elif serial_data == global_var.CLOSE_KEY:
                            # no action during opening/closing cycle
                            if global_var.DEV_STATE != global_var.STATE_CLOSING or \
                               global_var.DEV_STATE != global_var.STATE_OPENING:
                                # door already closed ?
                                sensors_values = motor_control.get_sensors(logger)
                                if sensors_values == SENSOR_VALUES_OPEN:
                                    global_var.DEV_STATE = global_var.STATE_CLOSING
                                elif sensors_values == SENSOR_VALUES_CLOSE:
                                    print("Already in close state !!")
                                elif sensors_values in (SENSOR_VALUES_SLIT1,
                                SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                    global_var.DEV_STATE = global_var.STATE_CLOSING
                                else:
                                    print("Motion feedback sensor fault !!")
                            print("cap CLOSE")
                            logger.info("CLOSE")

                        elif serial_data == global_var.FORCE_OPEN_KEY:
                            # door already opened ?
                            sensors_values = motor_control.get_sensors(logger)
                            if sensors_values == SENSOR_VALUES_CLOSE:
                                global_var.BYPASS_OBSTACLE_DETECTION = 1
                                global_var.DEV_STATE = global_var.STATE_OPENING
                            elif sensors_values == SENSOR_VALUES_OPEN:
                                print("Already in open state !!")
                            elif sensors_values in (SENSOR_VALUES_SLIT1,
                            SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                global_var.BYPASS_OBSTACLE_DETECTION = 1
                                global_var.DEV_STATE = global_var.STATE_OPENING
                            else:
                                print("Motion feedback sensor fault !!")
                            print("cap FORCE OPEN")
                            logger.info("FORCE OPEN")

                        elif serial_data == global_var.FORCE_CLOSE_KEY:
                            # door already closed ?
                            sensors_values = motor_control.get_sensors(logger)
                            if sensors_values == SENSOR_VALUES_OPEN:
                                global_var.BYPASS_OBSTACLE_DETECTION = 1
                                global_var.DEV_STATE = global_var.STATE_CLOSING
                            elif sensors_values == SENSOR_VALUES_CLOSE:
                                print("Already in close state !!")
                            elif sensors_values in (SENSOR_VALUES_SLIT1,
                            SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                global_var.BYPASS_OBSTACLE_DETECTION = 1
                                global_var.DEV_STATE = global_var.STATE_CLOSING
                            else:
                                print("Motion feedback sensor fault !!")
                            print("cap FORCE CLOSE")
                            logger.info("FORCE CLOSE")

                        elif serial_data == global_var.GAME_KEY:
                            global_var.MODE = 3     # set mode to GAME
                            if not (0 < global_var.GPRESET <= 5):
                                global_var.GPRESET = 1

                            if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                                loc = global_var.GPRESET - 1
                                global_var.PRESET_ID = global_var.GAME_MODE_PRESETS[loc][2]
                            else:
                                if not global_var.GPRESET:
                                    global_var.GPRESET = 1
                                    loc = global_var.GPRESET - 1
                                    global_var.PRESET_ID = global_var.GAME_MODE_PRESETS[loc][2]
                                else:
                                    loc = global_var.GPRESET - 1
                                    global_var.PRESET_ID = global_var.GAME_MODE_PRESETS[loc][2]

                            print("cap GAME MODE")
                            logger.info("GAME MODE")
                            print(f"PRESET id {global_var.PRESET_ID}")
                            logger.info(f"PRESET id {global_var.PRESET_ID}")
                            print(f"cap SET GAME PRESET {global_var.GPRESET}")
                            logger.info(f"SET GAME PRESET {global_var.GPRESET}")
                            loc = global_var.GPRESET - 1
                            print(f"PRESET id {global_var.GAME_MODE_PRESETS[loc][2]}")
                            logger.info(f"PRESET id {global_var.GAME_MODE_PRESETS[loc][2]}")
                            print(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                            logger.debug(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                            global_var.SEND_STATUS = 1
                            update_web_app_preset(logger)
                            time.sleep(2)                   # wait time for next key press

                        elif serial_data == global_var.WORK_KEY:
                            global_var.MODE = 4     # set mode to WORK
                            if not (0 < global_var.WPRESET <= 5):
                                global_var.WPRESET = 1

                            if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                                loc = global_var.WPRESET - 1
                                global_var.PRESET_ID = global_var.WORK_MODE_PRESETS[loc][2]
                            else:
                                if not global_var.WPRESET:
                                    global_var.WPRESET = 1
                                    loc = global_var.WPRESET - 1
                                    global_var.PRESET_ID = global_var.WORK_MODE_PRESETS[loc][2]
                                else:
                                    loc = global_var.WPRESET - 1
                                    global_var.PRESET_ID = global_var.WORK_MODE_PRESETS[loc][2]

                            print("cap WORK MODE")
                            logger.info("WORK MODE")
                            print(f"PRESET id {global_var.PRESET_ID}")
                            logger.info(f"PRESET id {global_var.PRESET_ID}")
                            print(f"cap SET WORK PRESET {global_var.WPRESET}")
                            logger.info(f"SET WORK PRESET {global_var.WPRESET}")
                            loc = global_var.WPRESET - 1
                            print(f"PRESET id {global_var.WORK_MODE_PRESETS[loc][2]}")
                            logger.info(f"PRESET id {global_var.WORK_MODE_PRESETS[loc][2]}")
                            print(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                            logger.debug(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                            global_var.SEND_STATUS = 1
                            update_web_app_preset(logger)
                            time.sleep(2)                   # wait time for next key press

                        elif serial_data == global_var.PRESET_LEFT_KEY:
                            print("cap PRESET LEFT")
                            logger.debug("PRESET LEFT")
                            if global_var.MODE == 3:
                                mode_str = "GAME"
                                if global_var.GPRESET > 0:
                                    global_var.GPRESET -= 1
                                    if global_var.GPRESET == 0:
                                        global_var.GPRESET = 5
                                print(f"SET {mode_str} PRESET {global_var.GPRESET}")
                                logger.info(f"SET {mode_str} PRESET {global_var.GPRESET}")
                                loc = global_var.GPRESET - 1
                                global_var.PRESET_ID = global_var.GAME_MODE_PRESETS[loc][2]
                                print(f"PRESET id {global_var.PRESET_ID}")
                                logger.info(f"PRESET id {global_var.PRESET_ID}")
                            else:
                                mode_str = "WORK"
                                if global_var.WPRESET > 0:
                                    global_var.WPRESET -= 1
                                    if global_var.WPRESET == 0:
                                        global_var.WPRESET = 5
                                print(f"SET {mode_str} PRESET {global_var.WPRESET}")
                                logger.info(f"SET {mode_str} PRESET {global_var.WPRESET}")
                                loc = global_var.WPRESET - 1
                                global_var.PRESET_ID = global_var.WORK_MODE_PRESETS[loc][2]
                                print(f"PRESET id {global_var.PRESET_ID}")
                                logger.info(f"PRESET id {global_var.PRESET_ID}")
                            update_web_app_preset(logger)
                            global_var.SEND_STATUS = 1
                            time.sleep(2)                   # wait time for next key press

                        elif serial_data == global_var.PRESET_RIGHT_KEY:
                            print("cap PRESET RIGHT")
                            logger.debug("PRESET RIGHT")
                            if global_var.MODE == 3:
                                mode_str = "GAME"
                                if global_var.GPRESET <= 5:
                                    global_var.GPRESET += 1
                                    if global_var.GPRESET == 6:
                                        global_var.GPRESET = 1
                                print(f"SET {mode_str} PRESET {global_var.GPRESET}")
                                logger.info(f"SET {mode_str} PRESET {global_var.GPRESET}")
                                loc = global_var.GPRESET - 1
                                global_var.PRESET_ID = global_var.GAME_MODE_PRESETS[loc][2]
                                print(f"PRESET id {global_var.PRESET_ID}")
                                logger.info(f"PRESET id {global_var.PRESET_ID}")
                            else:
                                mode_str = "WORK"
                                if global_var.WPRESET <= 5:
                                    global_var.WPRESET += 1
                                    if global_var.WPRESET == 6:
                                        global_var.WPRESET = 1
                                print(f"SET {mode_str} PRESET {global_var.WPRESET}")
                                logger.info(f"SET {mode_str} PRESET {global_var.WPRESET}")
                                loc = global_var.WPRESET - 1
                                global_var.PRESET_ID = global_var.WORK_MODE_PRESETS[loc][2]
                                print(f"PRESET id {global_var.PRESET_ID}")
                                logger.info(f"PRESET id {global_var.PRESET_ID}")
                            update_web_app_preset(logger)
                            global_var.SEND_STATUS = 1
                            time.sleep(2)                   # wait time for next key press

                        # config mode
                        elif serial_data == global_var.PAIR_KEY:
                            # Ignore repeated/noisy pair key events while pairing is active.
                            now = time.time()
                            if global_var.PAIRING_MODE or global_var.AP_MODE:
                                logger.debug("Ignoring pair key; pairing/AP mode already active")
                            elif now - last_pair_trigger_time < 10:
                                logger.debug("Ignoring pair key; debounce active")
                            else:
                                global_var.PAIRING_MODE = 1
                                last_pair_trigger_time = now
                                print("cap Configuration mode activated !")
                                logger.info("Configuration mode activated !")

                    # check POWER ON key only when powered off
                    if serial_data == global_var.POWER_KEY:
                        if not global_var.POWER_ON:
                            sensors_values = motor_control.get_sensors(logger)
                            # door already opened ?
                            # yes
                            if sensors_values == SENSOR_VALUES_OPEN:
                                global_var.DEV_STATE = global_var.STATE_OPEN
                            else:
                                global_var.DEV_STATE = global_var.STATE_CLOSE
                            print(f"global_var.dev_state {global_var.DEV_STATE}")
                            # no client present & invalid mode value
                            if global_var.ACTIVE_SOCKET_CLIENTS > 1 or global_var.loged_user:
                                pass
                            else:
                                print("Set Game mode")
                                if not global_var.MODE:
                                    global_var.MODE = 3
                                if not global_var.GPRESET:
                                    global_var.GPRESET = 1
                            global_var.POWER_ON = 1
                            print("cap POWER ON")
                            logger.info("POWER ON")
                            global_var.SEND_STATUS = 1
                        else:
                            global_var.POWER_ON = 0
                            global_var.DEV_STATE = global_var.STATE_NO
                            global_var.SEND_STATUS = 1
                            print("cap POWER OFF")
                            logger.info("POWER OFF")

                    if serial_data == "OK":
                        global_var.CAP_ACK_RECEIVED = 1

                time.sleep(0.01)

            except Exception as exp:
                logger.critical(f"CapSenseKeypad read thread error: {exp}", exc_info=True)
                time.sleep(0.5)
