"""
Filename: bluetooth_control.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: thread to control the
communication with BM64 DSPK module
"""

import time
from threading import Thread
from threading import Lock
import serial
from . import global_var
from . import io_expander as ioexp

# WAKEUP: 2 bytes, START:2, LH:2, LL:2, CHKSUM:2
# "aa" -> 2 bytes
FIX_BYTES = 10

# Commands
# 4th byte is cmd op code
CMD1 = "AA 00 03 02 00 51 AA"               # power on key press
CMD2 = "AA 00 03 02 00 52 A9"               # power on key release
CMD4 = "AA 00 03 02 00 5D 9E"               # fast enter pairing mode
CMD5 = "AA 00 07 05 56 45 52 54 49 58 12"   # adv name "VERTIX"
CMD6 = "AA 00 03 02 00 6B 90"               # exit pairing mode
CMD7 = "AA 00 02 18 0F D7"                  # disconnect all connections
CMD8 = "AA 00 03 02 00 53 A8"               # power off key press
CMD9 = "AA 00 03 02 00 54 A7"               # power off key release
CMD_VOL_UP = "AA 00 03 02 00 30 CB"         # increase speaker gain
CMD_VOL_DN = "AA 00 03 02 00 31 CA"         # decrease speaker gain

# Acknowledgements
ACK_CMD = "00 AA 00 03 00 02 00 FB".lower()         # ack for cmd '02' complete
ACK5  = "00 AA 00 03 00 05 00 F8".lower()           # ack for cmd '05' complete
ACK18 = "00 AA 00 03 00 18 00 E5".lower()           # ack for cmd '18' complete
ACK_PAIRING = "00 AA 00 03 01 01 00 FB".lower()     # device under paring mode
ACK_STANDBY = "00 AA 00 03 01 0F 00 ED".lower()     # device under standby mode
ACK_LINK = "00 AA 00 03 01".lower()                 # device connected / disconnected

# BTM_Status events
PAIR_FAIL = "04"
HF_HS_CONNECTED = "05"
A2DP_CONNECTED = "06"
HF_DISCONNECTED = "07"
A2DP_DISCONNECTED = "08"
SCO_CONNECTED = "09"
SCO_DISCONNECTED = "0A"
AVRCP_CONNECTED = "0B"
AVRCP_DISCONNECTED = "0C"
SPP_CONNECTED = "0D"
SSPP_IAP_DISCONNECTED = "0E"
IAP_CONNECTED = "10"
ACL_DISCONNECTED = "11"
MAP_CONNECTED = "12"
MAP_DISCONNECTED = "14"
ACL_CONNECTED = "15"
SPP_IAP_DISCONNECTED = "16"
LACL_CONNECTED = "17"

STANDBY_MODE = 0
BLE_PAIRING_MODE = 0
DEVICE_CONNECTED = 0
PREVIOUS_CMD_RESPONSE = ""
prev_cmd_resp_list = []
SERIAL_CONNECTION = None
SERIAL_LOCK = Lock()


def play_device_connected():
    """
    Play activity complete audio when a device gets connected.
    Stop earlier playback if any.
    Returns: nothing
    """
    if global_var.PLAY_AUDIO:
        global_var.STOP_PLAYBACK = 1
        count = 0
        while global_var.STOP_PLAYBACK:
            time.sleep(0.1)
            count += 1
            if count >= 20:
                global_var.STOP_PLAYBACK = 0
                break
    global_var.PLAY_AUDIO = "ACTIVITY_COMPLETE"


def device_connected():
    """
    This method is called when a device gets connected. It sets
    global variable DEVICE_CONNECTED. Plays device connected audio
    if DEVICE_CONNECTED is not set.
    Returns: nothing
    """
    global STANDBY_MODE
    global DEVICE_CONNECTED
    if not DEVICE_CONNECTED:
        STANDBY_MODE = 0
        DEVICE_CONNECTED = 1
        print("device connected")
        play_device_connected()


def serial_read(ser, logger):
    """
    This method is called when a bm64 serial port gets read. It reads all valid
    responses based on their length and adds them to list prev_cmd_resp_list.
    This method runs as a thread so that it receives all responses from bm64.
    If standby mode acknowledgement is received then STANDBY_MODE is set.
    If bm64 sends pairing mode response then BLE_PAIRING_MODE is set.
    Args:
        ser: serial port instance
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    global STANDBY_MODE
    global BLE_PAIRING_MODE
    global DEVICE_CONNECTED
    global PREVIOUS_CMD_RESPONSE
    global prev_cmd_resp_list
    response = ""
    length = 0
    prev_cmd_resp_list = []
    while 1:
        try:
            ser_buffer = ser.read(1)
            if len(ser_buffer) > 0:
                byte_str = ser_buffer.hex()
                response += byte_str
                if length == 0 and response[2:4] == "aa" and len(response) > 6:
                    length = int(response[-2:], 16) * 2 + FIX_BYTES
                    print(f"length: {length}")
                if length != 0 and len(response) == length:
                    PREVIOUS_CMD_RESPONSE = response[:length][:]
                    print(PREVIOUS_CMD_RESPONSE)
                    # logger.debug(f"RESPONSE {PREVIOUS_CMD_RESPONSE}")
                    prev_cmd_resp_list.append(PREVIOUS_CMD_RESPONSE)
                    response = response[length:]
                    # device in standby mode
                    if PREVIOUS_CMD_RESPONSE == ACK_STANDBY.replace(" ", ""):
                        STANDBY_MODE = 1
                        print("standby mode")
                    # device in pairing mode
                    if PREVIOUS_CMD_RESPONSE == ACK_PAIRING.replace(" ", ""):
                        BLE_PAIRING_MODE = 1
                        print("pairing mode active")
                    # device disconnected events
                    if PREVIOUS_CMD_RESPONSE[0:10] == ACK_LINK.replace(" ", ""):
                        if PREVIOUS_CMD_RESPONSE[10:12] in (
                                PAIR_FAIL, HF_DISCONNECTED, A2DP_DISCONNECTED,
                                SCO_DISCONNECTED, AVRCP_DISCONNECTED, SSPP_IAP_DISCONNECTED,
                                ACL_DISCONNECTED, MAP_DISCONNECTED, SPP_IAP_DISCONNECTED
                        ):
                            DEVICE_CONNECTED = 0
                            BLE_PAIRING_MODE = 0
                    # device connected events
                    if PREVIOUS_CMD_RESPONSE[0:10] == ACK_LINK.replace(" ", ""):
                        if PREVIOUS_CMD_RESPONSE[10:12] in (
                                HF_HS_CONNECTED, A2DP_CONNECTED, SCO_CONNECTED,
                                AVRCP_CONNECTED, SPP_CONNECTED, IAP_CONNECTED,
                                MAP_CONNECTED, ACL_CONNECTED, LACL_CONNECTED
                        ):
                            BLE_PAIRING_MODE = 0
                            device_connected()
                    length = 0
            time.sleep(0.01)

        except Exception as error:
            logger.error(f"Error in BluetoothControl serial_read thread: {error}", exc_info=True)


def send_cmd_bm64(serial_connection, cmd):
    """
    This method converts the "cmd" to bytes & writes it on bm64 serial port.
    Args:
        serial_connection: serial connection instance to write to.
        cmd: command to send.
    Returns: nothing
    """
    data = bytes.fromhex(cmd)
    print(data)
    serial_connection.write(data)


def send_bm64_volume_cmd(cmd, logger=None):
    """
    Send a BM64 volume command without changing connection state.
    """
    if SERIAL_CONNECTION is None:
        if logger:
            logger.warning("BM64 serial connection absent; volume command skipped")
        return False
    if not DEVICE_CONNECTED:
        if logger:
            logger.debug("BM64 volume command skipped; no Bluetooth device connected")
        return False

    try:
        with SERIAL_LOCK:
            send_cmd_bm64(SERIAL_CONNECTION, cmd)
        return True
    except Exception as error:
        if logger:
            logger.error(f"BM64 key command failed: {error}", exc_info=True)
        return False


def volume_down(logger=None):
    """
    Lower BM64 Bluetooth audio volume by one step.
    """
    return send_bm64_volume_cmd(CMD_VOL_DN, logger)


def volume_up(logger=None):
    """
    Raise BM64 Bluetooth audio volume by one step.
    """
    return send_bm64_volume_cmd(CMD_VOL_UP, logger)


class BluetoothControl(Thread):
    """
    This class is responsible for sending data to bm64 module.
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

    def run(self):
        global STANDBY_MODE
        global BLE_PAIRING_MODE
        global DEVICE_CONNECTED
        global prev_cmd_resp_list
        global SERIAL_CONNECTION

        STANDBY_MODE = 0
        DEVICE_CONNECTED = 1 # disconnect all connections at first power on

        logger = self.logger
        logger.info("BluetoothControl thread started")

        serial_connection = serial.Serial(
            port=global_var.BLUETOOTH_SERIAL_PORT,
            baudrate=115200,
            bytesize=serial.EIGHTBITS,
            timeout=0.5,
            stopbits=serial.STOPBITS_ONE,
            parity=serial.PARITY_NONE
        )
        SERIAL_CONNECTION = serial_connection

        # bluetooth serial read thread - read responses from bm64
        rt = Thread(target=serial_read, args=[serial_connection, logger])
        rt.start()

        cmd = 0
        comm_failure = 0
        first_power_on = 1
        bluetooth_init_done = 0

        while 1:
            try:
                if global_var.POWER_ON:
                    if bluetooth_init_done == 0:
                        print("Putting bluetooth module in pairing mode")
                        logger.debug("Putting bluetooth module in pairing mode")
                        retries = 0
                        while 1:
                            prev_cmd_resp_list = []
                            send_cmd_bm64(serial_connection, CMD1)
                            send_cmd_bm64(serial_connection, CMD2)
                            # wait 10 seconds for paired device to auto-connect
                            # exit immediately when device gets connected
                            wait_count = 0
                            while wait_count < 10:
                                time.sleep(1)
                                wait_count += 1
                                if DEVICE_CONNECTED:
                                    break
                            print(prev_cmd_resp_list)
                            expected_response = ACK_CMD.replace(" ", "")
                            if any(expected_response in val for val in prev_cmd_resp_list):
                                print("12 ok")
                                if BLE_PAIRING_MODE:
                                    cmd = 3
                                    print("device already in pairing mode")
                                    logger.debug("device already in pairing mode")
                                elif DEVICE_CONNECTED:
                                    cmd = 3
                                    print("device already connected")
                                    logger.debug("device already connected")
                                else:
                                    cmd = 1
                                prev_cmd_resp_list = []
                                break
                            time.sleep(0.5)
                            retries += 1
                            if retries >= 3:
                                comm_failure = 1
                                logger.error("Bluetooth audio module communication failure !")
                                break
                        if not comm_failure and cmd in (1, 3):
                            data = bytes.fromhex(CMD5)
                            print(f"Changing advertising name to '{data[4:10].decode()}'")
                            logger.debug(f"Changing advertising name to '{data[4:10].decode()}'")
                            retries = 0
                            while 1:
                                prev_cmd_resp_list = []
                                send_cmd_bm64(serial_connection, CMD5)
                                time.sleep(1)
                                print(prev_cmd_resp_list)
                                expected_response = ACK5.replace(" ", "")
                                if any(expected_response in val for val in prev_cmd_resp_list):
                                    print("5 ok")
                                    if cmd != 3:
                                        cmd = 2
                                    prev_cmd_resp_list = []
                                    break
                                time.sleep(0.5)
                                retries += 1
                                if retries >= 3:
                                    comm_failure = 1
                                    logger.error("Bluetooth audio module communication failure !")
                                    break
                        if not comm_failure and cmd == 2:
                            retries = 0
                            while 1:
                                prev_cmd_resp_list = []
                                send_cmd_bm64(serial_connection, CMD4)
                                time.sleep(1)
                                print(prev_cmd_resp_list)
                                expected_response = ACK_CMD.replace(" ", "")
                                if any(expected_response in val for val in prev_cmd_resp_list):
                                    print("4 ok")
                                    cmd = 3
                                    prev_cmd_resp_list = []
                                    break
                                time.sleep(0.5)
                                retries += 1
                                if retries >= 3:
                                    comm_failure = 1
                                    logger.error("Bluetooth audio module communication failure !")
                                    break
                        if not comm_failure:
                            bluetooth_init_done = 1
                    else:
                        if STANDBY_MODE and not DEVICE_CONNECTED and not BLE_PAIRING_MODE \
                        and not comm_failure:
                            retries = 0
                            while 1:
                                print("Activating pairing mode again...")
                                prev_cmd_resp_list = []
                                send_cmd_bm64(serial_connection, CMD4)
                                time.sleep(1)
                                expected_response = ACK_CMD.replace(" ", "")
                                if any(expected_response in val for val in prev_cmd_resp_list):
                                    print(prev_cmd_resp_list)
                                    print("4 ok")
                                    cmd = 3
                                    prev_cmd_resp_list = []
                                    DEVICE_CONNECTED = 0
                                    STANDBY_MODE = 0
                                    BLE_PAIRING_MODE = 1
                                    break
                                time.sleep(0.5)
                                retries += 1
                                if retries >= 3:
                                    comm_failure = 1
                                    logger.error("Bluetooth audio module communication failure !")
                                    break
                                if BLE_PAIRING_MODE:
                                    break
                else:
                    # # disconnect all connections
                    # if not comm_failure and DEVICE_CONNECTED:
                    #     print(f"disconnecting all connections")
                    #     logger.debug(f"disconnecting all connections")
                    #     retries = 0
                    #     while 1:
                    #         prev_cmd_resp_list = []
                    #         send_cmd_bm64(serial_connection, CMD7)
                    #         time.sleep(1)
                    #         expected_response = ACK18.replace(" ", "")
                    #         if any(expected_response in val for val in prev_cmd_resp_list):
                    #             print(prev_cmd_resp_list)
                    #             print("disconnected all connections")
                    #             logger.debug("disconnected all connections")
                    #             DEVICE_CONNECTED = 0
                    #             prev_cmd_resp_list = []
                    #             break
                    #         time.sleep(0.5)
                    #         retries += 1
                    #         if retries >= 3:
                    #             comm_failure = 1
                    #             logger.error("Bluetooth audio module communication failure !")
                    #             break
                    #
                    #
                    # # exit pairing mode
                    # if not comm_failure and bluetooth_init_done and BLE_PAIRING_MODE:
                    #     print(f"exiting pairing mode")
                    #     logger.debug(f"exiting pairing mode")
                    #     retries = 0
                    #     while 1:
                    #         prev_cmd_resp_list = []
                    #         send_cmd_bm64(serial_connection, CMD6)
                    #         time.sleep(1)
                    #         expected_response = ACK_CMD.replace(" ", "")
                    #         if any(expected_response in val for val in prev_cmd_resp_list):
                    #             print(prev_cmd_resp_list)
                    #             print("exited pairing mode")
                    #             logger.debug("exited pairing mode")
                    #             BLE_PAIRING_MODE = 0
                    #             bluetooth_init_done = 0
                    #             prev_cmd_resp_list = []
                    #             break
                    #         time.sleep(0.5)
                    #         retries += 1
                    #         if retries >= 3:
                    #             comm_failure = 1
                    #             logger.error("Bluetooth audio module communication failure !")
                    #             break

                    # enter power off mode
                    if not comm_failure and (bluetooth_init_done or first_power_on):
                        print("entering power off mode")
                        logger.debug("entering power off mode")
                        retries = 0
                        while 1:
                            prev_cmd_resp_list = []
                            send_cmd_bm64(serial_connection, CMD8)
                            send_cmd_bm64(serial_connection, CMD9)
                            time.sleep(1)
                            expected_response = ACK_CMD.replace(" ", "")
                            if any(expected_response in val for val in prev_cmd_resp_list):
                                print(prev_cmd_resp_list)
                                print("entered power off mode")
                                logger.debug("entered power off mode")
                                BLE_PAIRING_MODE = 0
                                DEVICE_CONNECTED = 0
                                first_power_on = 0
                                bluetooth_init_done = 0
                                prev_cmd_resp_list = []
                                break
                            time.sleep(0.5)
                            retries += 1
                            if retries >= 3:
                                comm_failure = 1
                                logger.error("Bluetooth audio module communication failure !")
                                break

                time.sleep(0.1)

            except Exception as error:
                logger.error(f"Error in BluetoothControl thread {error}", exc_info=True)
                time.sleep(1)
