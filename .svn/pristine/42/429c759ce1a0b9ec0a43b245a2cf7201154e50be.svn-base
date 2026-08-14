"""
Filename: leds.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-28
Description: thread to send commands to control board
"""

import os
import time
from threading import Thread
import serial
from . import global_var

INT_SENS_CALIB_FILE = "/home/linaro/calibration_data_internal_sensors"

EXTERNAL_OBSTACLE_CMD = "*EXT1#"
INTERNAL_OBSTACLE_CMD1 = "*INT1#"
INTERNAL_OBSTACLE_CMD2 = "*INT2#"
CALIB_SENSORS_CMD = "*CAL1#"


class LEDS(Thread):
    """
    class used to write to control board
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

        # Init serial interface
        self.serial_connection = serial.Serial(
            port=global_var.CONTROLLER_SERIAL_PORT,
            baudrate=115200,
            bytesize=serial.EIGHTBITS,
            timeout=0,
            stopbits=serial.STOPBITS_ONE,
            parity=serial.PARITY_NONE,
            write_timeout=1)

    def run(self):
        logger = self.logger

        logger.info("LEDS thread started")
        logger.info("Resetting all LED Strips")

        per_led_bytes = 12
        global_var.LED_PATTERN1 = "*01" + "0" * (22 * per_led_bytes) + "#"
        global_var.LED_PATTERN2 = "*02" + "0" * (8 * per_led_bytes) + "#"
        global_var.LED_PATTERN3 = "*03" + "0" * (22 * per_led_bytes) + "#"
        global_var.LED_PATTERN4 = "*04" + "0" * (7 * per_led_bytes) + "#"
        global_var.LED_PATTERN5 = "*05" + "0" * (7 * per_led_bytes) + "#"
        global_var.LED_PATTERN6 = "*06" + "0" * (22 * per_led_bytes) + "#"
        global_var.LED_PATTERN7 = "*07" + "0" * (8 * per_led_bytes) + "#"
        global_var.LED_PATTERN8 = "*08" + "0" * (22 * per_led_bytes) + "#"
        global_var.LED_PATTERN9 = "*09" + "0" * (7 * per_led_bytes) + "#"
        global_var.LED_PATTERN10 = "*10" + "0" * (7 * per_led_bytes) + "#"
        global_var.UPDATE = 1

        # read previously stored int sensors calib data
        # if data present, send the same to control board
        if os.path.isfile(INT_SENS_CALIB_FILE):
            if os.path.getsize(INT_SENS_CALIB_FILE):
                logger.info("Reading internal sensors calibration data file...")
                try:
                    with open(INT_SENS_CALIB_FILE, encoding='utf-8') as c_file:
                        data = c_file.read().strip()

                    # "*,Restoring_Done,val1,...,val9,#"
                    data_separated = data.split(",")
                    if len(data_separated) == 12:
                        val1 = f"{int(data_separated[2]):04d}"
                        val2 = f"{int(data_separated[3]):04d}"
                        val3 = f"{int(data_separated[4]):04d}"
                        val4 = f"{int(data_separated[5]):04d}"
                        val5 = f"{int(data_separated[6]):04d}"
                        val6 = f"{int(data_separated[7]):04d}"
                        val7 = f"{int(data_separated[8]):04d}"
                        val8 = f"{int(data_separated[9]):04d}"
                        val9 = f"{int(data_separated[10]):04d}"

                        retries = 0
                        cmd = (
                            f"*REST,{val1},{val2},{val3},{val4},"
                            f"{val5},{val6},{val7},{val8},{val9},#"
                        )
                        print(cmd)
                        global_var.RESTORE_INT_SENSOR_CALIB_DATA = 1
                        while retries < 3:
                            self.serial_connection.write(cmd.encode())
                            time.sleep(1)
                            if global_var.RESTORE_INT_SENSOR_CALIB_DATA == 0:
                                print("Restoring done !")
                                logger.info("Restoring done !")
                                break
                            print("retrying")
                            logger.error("retrying")
                            retries += 1
                except Exception as err:
                    global_var.RESTORE_INT_SENSOR_CALIB_DATA = 0
                    logger.error(f"Error: {err}", exc_info=True)

        while True:
            try:
                # LED preset update
                if global_var.UPDATE:
                    print("Updating LED pattern")
                    logger.info("Updating LED pattern")

                    # new method
                    combined_pattern = (
                            global_var.LED_PATTERN1[:-1] +
                            global_var.LED_PATTERN2[1:-1] +
                            global_var.LED_PATTERN3[1:-1] +
                            global_var.LED_PATTERN4[1:-1] +
                            global_var.LED_PATTERN5[1:-1] +
                            global_var.LED_PATTERN6[1:-1] +
                            global_var.LED_PATTERN7[1:-1] +
                            global_var.LED_PATTERN8[1:-1] +
                            global_var.LED_PATTERN9[1:-1] +
                            global_var.LED_PATTERN10[1:-1] +
                            global_var.LED_EFFECT +
                            global_var.LED_DIRECTION + "#"
                    )

                    print(combined_pattern)
                    logger.debug(combined_pattern)

                    global_var.LED_RETRIES = 0
                    while global_var.LED_RETRIES < 4:
                        self.serial_connection.write(combined_pattern.encode())
                        time.sleep(0.5)
                        if global_var.LEDS_UPDATED == 1:
                            print("LED Data Update Ack Received")
                            logger.info("LED Data Update Ack Received")
                            break
                        global_var.LED_RETRIES += 1
                        print(f"global_var.LED_RETRIES {global_var.LED_RETRIES}")
                        logger.debug(f"global_var.LED_RETRIES {global_var.LED_RETRIES}")
                        if global_var.LED_RETRIES >= 4:
                            print("Max LED retries done")
                            logger.error("Max LED retries done")
                            break
                    global_var.UPDATE = 0
                else:
                    time.sleep(0.1)

                # Obstacle Detection
                # obstacle detection send cmd (internal)
                if (
                    global_var.CHECK_OBSTACLE == 1 and
                    not global_var.CHECK_NOW and
                    not global_var.UPDATE
                ):
                    print("send command to check obstacle - internal whole area")
                    logger.debug("send command to check obstacle - internal whole area")
                    # check internal tof sensors - full area
                    print(INTERNAL_OBSTACLE_CMD1)
                    self.serial_connection.write(INTERNAL_OBSTACLE_CMD1.encode())
                    global_var.CHECK_NOW = 1

                elif (
                    global_var.CHECK_OBSTACLE == 3 and
                    not global_var.CHECK_NOW and
                    not global_var.UPDATE
                ):
                    print("send command to check obstacle - internal limited area")
                    logger.debug("send command to check obstacle - internal limited area")
                    # check internal tof sensors - short range
                    print(INTERNAL_OBSTACLE_CMD2)
                    self.serial_connection.write(INTERNAL_OBSTACLE_CMD2.encode())
                    global_var.CHECK_NOW = 1

                # obstacle detection send cmd (external)
                elif (
                    global_var.CHECK_OBSTACLE == 2 and
                    not global_var.CHECK_NOW and
                    not global_var.UPDATE
                ):
                    print("send command to check obstacle - external")
                    logger.debug("send command to check obstacle - external")
                    print(EXTERNAL_OBSTACLE_CMD)
                    self.serial_connection.write(EXTERNAL_OBSTACLE_CMD.encode())
                    global_var.CHECK_NOW = 1

                if (
                    global_var.SEND_SENSOR_CALIBRATION_CMD and
                    global_var.DEV_STATE == global_var.STATE_OPEN
                ):
                    print("send command to calibrate the sensors")
                    logger.debug("send command to calibrate the sensors")
                    print(CALIB_SENSORS_CMD)
                    self.serial_connection.write(CALIB_SENSORS_CMD.encode())
                    while global_var.SEND_SENSOR_CALIBRATION_CMD:
                        time.sleep(0.1)
                    # global_var.send_sensor_calibration_cmd = 0

            except Exception as exp:
                logger.critical(f"LEDS thread exception: {exp}", exc_info=False)
                time.sleep(1)
