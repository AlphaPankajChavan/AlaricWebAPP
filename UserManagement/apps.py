from django.apps import AppConfig
import os
import sys
import time
from threading import Thread
import logging
from logging import FileHandler
from logging import Formatter
from logging.handlers import RotatingFileHandler
from . import global_var
from . import audio_control
from . import bluetooth_control
from . import cap_sense_keypad
from . import cap_sense_keypad_write
from . import camera_control
from . import io_expander
from . import leds
from . import led_ultrasonic_read
from . import mobile_app
from . import motor_control
from . import web_control

# Disable
def blockPrint():
    sys.stdout = open(os.devnull, 'w')

# Restore
def enablePrint():
    sys.stdout = sys.__stdout__

class UsermanagementConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'UserManagement'
    def ready(self):
        # code to run ready() only once instead of default twice
        run_once = os.environ.get('CMDLINERUNNER_RUN_ONCE')
        if run_once is not None:
            return
        os.environ['CMDLINERUNNER_RUN_ONCE'] = 'True'

        # create logger  DEBUG,INFO,WARN,ERROR,CRITICAL
        logger = logging.getLogger('Alaric')
        logger.setLevel(logging.DEBUG)

        log_path = global_var.LOGFILE
        if os.name == 'nt' or not os.path.exists(os.path.dirname(log_path) or '.'):
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
            log_path = os.path.join(base_dir, 'logs', 'Alaric.log')
        os.makedirs(os.path.dirname(log_path), exist_ok=True)

        # create console handler and set level to debug
        MY_HANDLER = RotatingFileHandler(
            log_path, mode='a', maxBytes=100 * 1024 * 1024,
            backupCount=5, encoding=None, delay=False
        )

        # create formatter
        LOG_FORMATTER = logging.Formatter(
            '%(asctime)s - %(filename)17s:%(lineno)4s - %(levelname)s - %(message)s'
        )

        # add formatter to MY_HANDLER
        MY_HANDLER.setFormatter(LOG_FORMATTER)

        # add MY_HANDLER to logger
        logger.addHandler(MY_HANDLER)

        logger.info("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")
        logger.info(f"Game Station V{global_var.APPLICATION_VERSION}")
        logger.info("~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~")

        # disable print statements
        # blockPrint()

        # enable print statements
        enablePrint()

        if os.name == 'nt' or sys.platform.startswith('win'):
            logger.info("Windows environment detected; skipping hardware thread startup")
            return

        resp = io_expander.io_init()
        if resp == -1:
            print("Unable to initialize I2C peripherals !")
            logger.error("Unable to initialize I2C peripherals !")
            print("Functionality will not work !!")
            logger.error("Functionality will not work !!")

        # Start serial comm thread
        MANAGER12 = cap_sense_keypad.CapSenseKeypad(logger)
        THREAD12 = Thread(target=MANAGER12.run)
        THREAD12.start()

        # Start mobile app thread
        MANAGER2 = mobile_app.MobileApp(logger)
        THREAD2 = Thread(target=MANAGER2.run)
        THREAD2.start()

        # Start leds thread
        MANAGER3 = leds.LEDS(logger)
        THREAD3 = Thread(target=MANAGER3.run)
        THREAD3.start()

        # Start motor control thread
        MANAGER4 = motor_control.MotorControl(logger)
        THREAD4 = Thread(target=MANAGER4.run)
        THREAD4.start()

        # Start web control thread
        MANAGER5 = web_control.WebControl(logger)
        THREAD5 = Thread(target=MANAGER5.run)
        THREAD5.start()

        # Start bluetooth control thread
        MANAGER6 = bluetooth_control.BluetoothControl(logger)
        THREAD6 = Thread(target=MANAGER6.run)
        THREAD6.start()

        # Start audio control thread
        MANAGER7 = audio_control.AudioControl(logger)
        THREAD7 = Thread(target=MANAGER7.run)
        THREAD7.start()

        # Start serial write thread
        MANAGER8 = cap_sense_keypad_write.CapSenseKeypadWrite(logger)
        THREAD8 = Thread(target=MANAGER8.run)
        THREAD8.start()

        # Start led_ultrasonic_read thread
        MANAGER10 = led_ultrasonic_read.LedUltrasonicRead(logger)
        THREAD10 = Thread(target=MANAGER10.run)
        THREAD10.start()

        # Start camera control thread
        MANAGER11 = camera_control.CameraControl(logger)
        THREAD11 = Thread(target=MANAGER11.run)
        THREAD11.start()
