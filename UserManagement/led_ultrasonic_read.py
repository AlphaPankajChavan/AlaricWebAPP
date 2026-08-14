"""
Filename: led_ultrasonic_read.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: thread to read replies from control board
"""

import os
import time
from threading import Thread
from datetime import datetime
from zoneinfo import ZoneInfo   # pylint: disable=import-error
import serial
from . import global_var

INT_SENS_CALIB_FILE = "/home/linaro/calibration_data_internal_sensors"
FOLDER_PATH = "/home/linaro/sensor_data"


def check_obstacle_presence(response, logger):
    """
    Method to check obstacle presence from serial response frame
    Args:
        response: frame containing obstacle detection command response
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    start = response.find("*")
    if len(response) >= 14 and start != -1:
        try:
            int_sens_errors1 = int(response[start+5:start+7], 16)
            int_sens_errors2 = int(response[start+8:start+10], 16)
            ext_sens_errors = int(response[start+11:start+13], 16)
            if response[start+2:start+4] == "OA":
                if ext_sens_errors and \
                not global_var.BYPASS_OBSTACLE_DETECTION and \
                global_var.DEV_STATE == global_var.STATE_OPENING:
                    # pass
                    global_var.OBSTACLE_PRESENT_SENSOR = 1
                    print(f"Sensor error present while opening: {ext_sens_errors}")
                    logger.debug(f"Sensor error present while opening: {ext_sens_errors}")
                elif int_sens_errors1 or int_sens_errors2 and \
                not global_var.BYPASS_OBSTACLE_DETECTION and \
                global_var.DEV_STATE == global_var.STATE_CLOSING:
                    # pass
                    global_var.OBSTACLE_PRESENT_SENSOR = 1
                    print(
                        f"Sensor error present while closing: "
                        f"{int_sens_errors1} {int_sens_errors2}"
                    )
                    logger.debug(
                        f"Sensor error present while closing: "
                        f"{int_sens_errors1} {int_sens_errors2}"
                    )
                else:
                    global_var.OBSTACLE_PRESENT_SENSOR = 0
                    print("Obstacle Absent")
                    logger.debug("Obstacle Absent")
                global_var.CHECK_OBSTACLE = 0
                global_var.CHECK_NOW = 0
            elif response[start+2:start+4] == "OP":
                if not global_var.BYPASS_OBSTACLE_DETECTION:
                    global_var.OBSTACLE_PRESENT_SENSOR = 1
                    print("Obstacle Present")
                    logger.debug("Obstacle Present")
                global_var.CHECK_OBSTACLE = 0
                global_var.CHECK_NOW = 0
        except Exception as error:
            global_var.CHECK_NOW = 0
            logger.error(f"Error: {error}", exc_info=True)


class LedUltrasonicRead(Thread):
    """
    class used to read from control board having leds & sensors
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger
        self.file_path = f"{FOLDER_PATH}/dummy.txt"

        # Init serial interface
        self.serial_connection = serial.Serial(
            port=global_var.CONTROLLER_SERIAL_PORT,
            baudrate=115200,
            bytesize=serial.EIGHTBITS,
            timeout=0,
            stopbits=serial.STOPBITS_ONE,
            parity=serial.PARITY_NONE
        )

    def run(self):
        logger = self.logger

        logger.info("LedUltrasonicRead thread started")

        buffer = ""
        response = ""
        init_response_logging = 0

        while True:
            try:
                if global_var.POWER_ON:
                    if not init_response_logging:
                        # log obstacle check responses to a text file datewise
                        today_str = datetime.now().strftime("%Y-%m-%d")
                        today = f"2025{today_str[4:]}"  # force year to be 2025
                        file_name = (
                            f"Vertix_{today}_{global_var.APPLICATION_VERSION}_"
                            f"{global_var.CONTROL_BOARD_FIRMWARE_VERSION}.txt"
                        )
                        self.file_path = FOLDER_PATH + "/" + file_name
                        if not os.path.exists(FOLDER_PATH):
                            os.makedirs(FOLDER_PATH)
                            print(f"Folder created at: {FOLDER_PATH}")
                            logger.debug(f"Folder created at: {FOLDER_PATH}")
                        else:
                            print(f"Folder already exists at: {FOLDER_PATH}")
                            logger.debug(f"Folder already exists at: {FOLDER_PATH}")
                        # Check existence
                        if os.path.isfile(self.file_path):
                            print(f"File already exists at: {self.file_path}")
                            logger.debug(f"File already exists at: {self.file_path}")
                        else:
                            print(f"File does not exist. Creating at: {self.file_path}")
                            logger.debug(f"File does not exist. Creating at: {self.file_path}")
                            with open(self.file_path, 'w', encoding='utf-8'):
                                pass
                        init_response_logging = 1

                ser_buffer = self.serial_connection.read(120)
                if len(ser_buffer) > 0:
                    response += ser_buffer.decode()[:] # decode bytes & append
                    print(f"led serial: {response}")
                    logger.debug(f"led serial: {response}")
                    if '#' in response:
                        buffer += response
                        start = buffer.find('*,O')
                        end = buffer.find('#', start)
                        if start != -1 and end != -1:
                            frame = buffer[start:end + 1]
                            if frame.startswith('*,O') and frame.endswith('#'):
                                with open(self.file_path, "a", encoding="utf-8") as f:
                                    timestamp = datetime.now(ZoneInfo('Asia/Kolkata'))
                                    f.write(f"{timestamp.strftime('%H:%M:%S')} - {frame}\n")
                        buffer = buffer[end + 1:] if end != -1 else buffer
                    else:
                        buffer += response

                # while opening
                if global_var.DEV_STATE == global_var.STATE_OPENING:
                    check_obstacle_presence(response, logger)
                    response = ""
                    # check for external obstacle if not already detected
                    if global_var.CHECK_OBSTACLE == 0 and \
                    global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
                    global_var.CHECK_NOW == 0 and \
                    global_var.CONTINUOUS_DETECTION_ENABLE:
                        global_var.CHECK_OBSTACLE = 2
                        print("check for obstacle during opening")
                        logger.debug("check for obstacle during opening")

                # while closing
                if global_var.DEV_STATE == global_var.STATE_CLOSING:
                    check_obstacle_presence(response, logger)
                    response = ""
                    # check for internal obstacle if not already detected
                    if not global_var.CHECK_OBSTACLE and \
                    not global_var.OBSTACLE_PRESENT_SENSOR and \
                    not global_var.CHECK_NOW and \
                    global_var.CONTINUOUS_DETECTION_ENABLE:
                        global_var.CHECK_OBSTACLE = 3
                        print("check for obstacle during closing")
                        logger.debug("check for obstacle during closing")

                # LED update response check
                if global_var.UPDATE:
                    if "LED_Data_Received" in response:
                        response = ""
                        global_var.LEDS_UPDATED = 1

                if "Calibration_Done" in response:
                    if len(response)>=65:
                        start_loc = response.find("*")
                        if len(response[start_loc:])>=65 and response[start_loc+64] == "#":
                            global_var.SEND_SENSOR_CALIBRATION_CMD = 0
                            print("Calibration_done")
                            print(f"response: {response}")
                            # enable only after web app issue gets sorted
                            with open(INT_SENS_CALIB_FILE, "w", encoding="utf-8") as c_file:
                                c_file.write(response)
                            response = ""

                if "Restoring_Done" in response:
                    global_var.RESTORE_INT_SENSOR_CALIB_DATA = 0
                    response = ""

            except Exception as exp:
                logger.critical(f"LedUltrasonicRead thread error: {exp}", exc_info=False)
                time.sleep(1)
