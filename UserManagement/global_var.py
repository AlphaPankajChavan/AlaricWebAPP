"""
Filename: global_var.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: global variables used across all threads for data exchange
"""

APPLICATION_VERSION = "1.0.28"
CONTROL_BOARD_FIRMWARE_VERSION = "1.0.2"
BLUETOOTH_SERIAL_PORT = "/dev/ttyS3"
EXT_KEYPAD_SERIAL_PORT = "/dev/ttyS0"      # Ext Capsense Port J2
INT_KEYPAD_SERIAL_PORT = "/dev/ttyS4"      # Int Capsense Port J35
CONTROLLER_SERIAL_PORT = "/dev/ttyS8"
LOGFILE = "/home/linaro/Alaric_sbc/GameStationApp.log"

# default company presets for game mode
GAME_MODE_PRESETS = [
    ['x', 'x', '0',
     '01', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '02', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '03', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '04', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '05', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '06', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '07', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '08', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '09', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '10', '255', '0', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01'],

    ['x', 'x', '0',
     '01', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '02', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '03', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '04', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '05', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '06', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '07', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '08', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '09', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01',
     '10', '0', '0', '255', '255', '0', '29', '0', '0', '255', '04', '00', '01'],

    ['x', 'x', '0',
     '01', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '02', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '03', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '04', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '05', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '06', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '07', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '08', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '09', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01',
     '10', '0', '0', '255', '0', '255', '58', '0', '0', '255', '04', '00', '01'],

    ['x', 'x', '0',
     '01', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '02', '0', '54', '255', '255', '22', '0', '0', '54', '255', '04', '00', '01',
     '03', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '04', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '02',
     '05', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '06', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '07', '0', '54', '255', '255', '22', '0', '0', '54', '255', '04', '00', '01',
     '08', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '09', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01',
     '10', '0', '54', '255', '255', '22', '0', '255', '22', '0', '04', '00', '01'],

    ['x', 'x', '0',
     '01', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '02', '0', '255', '0', '255', '53', '0', '0', '255', '0', '04', '00', '01',
     '03', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '04', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '05', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '06', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '07', '0', '255', '0', '255', '53', '0', '0', '255', '0', '04', '00', '01',
     '08', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '09', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01',
     '10', '0', '255', '0', '255', '53', '0', '255', '0', '0', '04', '00', '01']
]

# default company presets for work mode
WORK_MODE_PRESETS = [
    ['x', 'x', '0',
     '01', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '02', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '03', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '04', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '05', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '06', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '07', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '08', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '09', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02',
     '10', '212', '232', '255', '212', '232', '255', '212', '232', '255', '04', '00', '02'],

    ['x', 'x', '0',
     '01', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '02', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '03', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '04', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '05', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '06', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '07', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '08', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '09', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02',
     '10', '255', '243', '220', '255', '243', '220', '255', '243', '220', '04', '00', '02'],

    ['x', 'x', '0',
     '01', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '02', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '03', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '04', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '05', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '06', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '07', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '08', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '09', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02',
     '10', '255', '201', '100', '255', '201', '100', '255', '201', '100', '04', '00', '02'],

    ['x', 'x', '0',
     '01', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '02', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '03', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '04', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '05', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '06', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '07', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '08', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '09', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02',
     '10', '255', '131', '34', '255', '131', '34', '255', '131', '34', '04', '00', '02'],

    ['x', 'x', '0',
     '01', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '02', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '03', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '04', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '05', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '06', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '07', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '08', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '09', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02',
     '10', '255', '115', '23', '255', '115', '23', '255', '115', '23', '04', '00', '02']
]

# machine states
STATE_NO = 0
STATE_OPEN = 1
STATE_CLOSE = 2
STATE_OPENING = 3
STATE_CLOSING = 4

# capsense keypad key responses
POWER_KEY = "01"
STOP_KEY = "09"
OPEN_KEY = "02"
CLOSE_KEY = "03"
GAME_KEY = "04"
WORK_KEY = "05"
PRESET_LEFT_KEY = "06"
PRESET_RIGHT_KEY = "07"
LOCK_KEY = "08"
PAIR_KEY = "10"
FORCE_OPEN_KEY = "11"
FORCE_CLOSE_KEY = "12"

# variables
LAST_PRESET = []                    # holds last applied preset RGB data for all strips
GPRESET = 0                         # GAME_MODE_PRESETS list location pointer
WPRESET = 0                         # WORK_MODE_PRESETS list location pointer
LED_EFFECT = "11"                   # LED effect to show
LED_DIRECTION = "01"                # Direction of LED effect (if applicable)
LED_PATTERN1 = ""                   # led strip1 RGB data buffer
LED_PATTERN2 = ""                   # led strip2 RGB data buffer
LED_PATTERN3 = ""                   # led strip3 RGB data buffer
LED_PATTERN4 = ""                   # led strip4 RGB data buffer
LED_PATTERN5 = ""                   # led strip5 RGB data buffer
LED_PATTERN6 = ""                   # led strip6 RGB data buffer
LED_PATTERN7 = ""                   # led strip7 RGB data buffer
LED_PATTERN8 = ""                   # led strip8 RGB data buffer
LED_PATTERN9 = ""                   # led strip9 RGB data buffer
LED_PATTERN10 = ""                  # led strip10 RGB data buffer
PLAY_AUDIO = ""                     # wav audio file name pointer
AUDIO_SELECT = "EXTERNAL"           # audio channels selection (INT/EXT/BOTH)
ENABLE_VOICE_CMDS = 1               # set to enable voice command control
LED_RETRIES = 0                     # led write retries
CAP_ACK_RECEIVED = 0                # acknowledgement from external capsense
SOUND_ENABLE = 1                    # enable audio playback from bluetooth & sbc (1:yes, 0:no)
LIGHTS_ON = 1                       # enable RGB led lights (1:yes, 0:no)
POWER_CYCLE_RESET = 1               # 1:restore to Open state if last state of machine is
                                    # blank(unknown) after power cycle, 0:do nothing

# flags
MODE = 0                            # mode (0:no mode, 3: game, 4: work)
UPDATE = 0		                    # write led strip data buffers on CONTROLLER_SERIAL_PORT
POWER_ON = 0                        # machine power status (1:on, 0:off)
DEV_STATE = 0                       # machine state (refer machine states defined above)
SEND_STATUS = 0                     # send machine status to mobile app
# conn_closed = 0
DISABLE_KEYPAD = 0                  # capsense keypad lock status (1:locked, 0:unlocked)
# time_cnt = 0
# timer_active = 0
# stop_timer = 0
# enable_motor_ctrl = 0
# send_cmd_capsense = 0
# disable_socket_disconnect = 1
STOP_PLAYBACK = 0                   # 1: stop currently playing audio, 0:pass
CHECK_OBSTACLE = 0                  # obstacle checking with sensors (1:before closing,
                                    # 2:while opening, 3:while closing)
OBSTACLE_PRESENT = 0                # obstacle present status (1:yes, 0:no)
SEND_OBSTACLE_RESPONSE = 0          # send obstacle detected response to mobile app
                                    # (1: during opening, 2:during closing)
# listening = 0
LEDS_UPDATED = 0                    # led RGB data reception acknowledgement (1:yes, 0:no)
PAIRING_MODE = 0                    # device configuration mode active status (1: yes, 0:no)
AP_MODE = 0                         # device access point mode active status (1: yes, 0:no)
WIFI_CONNECTED = 0                  # wifi connected (1:yes, 0:no)
CHECK_NOW = 0                       # 1: performs obstacle detection using sensors as per
                                    # check_obstacle value, 0:no
CONTINUOUS_DETECTION_ENABLE = 0     # 1: continuous obstacle detection enabled, 0:disabled
check_obstacle_camera = 0           # enable obstacle detection using camera (1:yes, 0:no)
SEND_SENSOR_CALIBRATION_CMD = 0     # 1:send command to perform sensor calibration, 0:no
calibrate_camera = 0                # 1:perform camera calibration, 0:no
CALIBRATE_MOTION = 0                # 1:perform motion calibration, 0:no
PRESET_ID = 0                       # unique preset id as set in cloud db
BYPASS_OBSTACLE_DETECTION = 0       # 1:do not perform obstacle detection
camera_error = 0                    # camera error will modify this value
obstacle_present_camera = 0         # 1:obstacle detected by camera
OBSTACLE_PRESENT_SENSOR = 0         # 1:obstacle detected by sensors below & above footrest
RESTORE_INT_SENSOR_CALIB_DATA = 0   # 1:sends stored sensor calibration data to control
                                    # board at each power reset
ACTIVE_SOCKET_CLIENTS = 0           # total active wifi socket clients count + 1
                                    # (parent socket is always active in listening mode)
gamecolor = 0
workcolor = 0
loged_user = 0                      # 1:web app user active

device_type = "vertix"              # type of machine (vertix/prymus)
device_mac_id = "222222222222"      # mac address of machine
device_name = "Vertix"              # controls web app UI (value:Vertix/Prymus)

# base_url = "https://alaricqa.azurewebsites.net"
base_url = "https://alarictest.azurewebsites.net"
