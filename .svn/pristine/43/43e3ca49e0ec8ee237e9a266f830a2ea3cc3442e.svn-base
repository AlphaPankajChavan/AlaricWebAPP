"""
Filename: cap_sense_keypad_write.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: external capsense serial write thread
"""

import time
from threading import Thread
import serial
from . import global_var

CMD_POWER_ON = "@1030000$"
CMD_POWER_OFF = "@0030000$"


class CapSenseKeypadWrite(Thread):
    """
    This class is used to update led indications on external capsense
    controller based on current state of machine. Next update occurs
    1 second after previous successful attempt. Total 10 attempts are
    made each after 0.2 second interval during failure.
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
            parity=serial.PARITY_NONE,
            write_timeout=1)

    def run(self):
        logger = self.logger

        logger.info("CapSenseKeypadWrite thread started")
        self.serial_connection.write(CMD_POWER_OFF.encode())

        while True:
            try:
                cmd = "@"

                # Pwr
                if global_var.POWER_ON:
                    cmd += "1"
                else:
                    cmd += "0"

                # Lock
                cmd += "0"

                # Wifi
                if global_var.POWER_ON:
                    if global_var.PAIRING_MODE == 1:
                        cmd += "1"  # WHITE LED Blinking
                    elif global_var.WIFI_CONNECTED == 1:
                        cmd += "0"  # WHITE LED On
                    else:
                        cmd += "2"  # RED LED On
                else:
                    cmd += "3"  # LED Off

                # Game mode ?
                if global_var.MODE == 3 and global_var.POWER_ON:
                    cmd += "1"
                else:
                    cmd += "0"

                # Work mode ?
                if global_var.MODE == 4 and global_var.POWER_ON:
                    cmd += "1"
                else:
                    cmd += "0"

                # Open/Closing ?
                if global_var.DEV_STATE == global_var.STATE_OPEN and global_var.POWER_ON:
                    cmd += "1"
                else:
                    cmd += "0"

                # Close/Opening ?
                if global_var.DEV_STATE == global_var.STATE_CLOSE and global_var.POWER_ON:
                    cmd += "1"
                else:
                    cmd += "0"

                cmd += "$"

                # update status on leds
                global_var.CAP_ACK_RECEIVED = 0
                self.serial_connection.write(cmd.encode())

                delay_counter = 0
                while True:
                    time.sleep(0.2)
                    if global_var.CAP_ACK_RECEIVED == 0:
                        self.serial_connection.write(cmd.encode())
                    else:
                        break
                    delay_counter += 1
                    if delay_counter >= 10:
                        # inform mobile app about
                        # capsense communication failure
                        print("Capsense comm failure")
                        break

                time.sleep(1)

            except Exception as exp:
                logger.critical(f"CapSenseKeypad write thread error: {exp}", exc_info=False)
                time.sleep(0.5)
