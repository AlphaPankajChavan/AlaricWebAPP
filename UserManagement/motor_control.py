"""
Filename: motor_control.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: motor control thread to control the motion
"""

import os
import time
import threading
from threading import Thread

try:
    import gpiod    # pylint: disable=import-error
    from gpiod.line import Direction, Value # pylint: disable=import-error
except ImportError:
    gpiod = None

    class Direction:  # type: ignore[no-redef]
        INPUT = "INPUT"

    class Value:  # type: ignore[no-redef]
        ACTIVE = 1
        INACTIVE = 0

from . import global_var
from .mobile_app import apply_white_for_camera

GAME_MODE = "03"
WORK_MODE = "04"

PWM_CHANNEL = 1
START_COUNT = 0

SENSOR_VALUES_CLOSE = "1000"
SENSOR_VALUES_SLIT1 = "0100"
SENSOR_VALUES_SLIT2 = "0010"
SENSOR_VALUES_OPEN  = "0001"

# Oriental stepper driver
# R2/R1 ON --> STEP sw 0 --> 500 P/R
START_PERIOD = 1200000  # 833.33 Hz
FAST_PERIOD =   400000  # 2.5 KHz

# Feedbacks - GPIOs - new mapping in new format
SLIT1   = [3, 19]     # slit top
SLIT2   = [0, 11]     # slit bot
OC_TOP  = [3, 18]     # top end
OC_BOT  = [0, 12]     # bot end

ACT_EXT  = [3, 20]   # actuator extend
ACT_RET  = [3, 21]   # actuator retract
# MD_PHASE = [3, 6]    # motor dir control
MD_PHASE = [3, 1]    # motor dir control - MD_SLEEP

LAST_STATE_FILE  = "/home/linaro/last_state"
MOTION_TIME_LOGS  = "/home/linaro/motion_timing"
TIMEKEEP_FILE    = "/home/linaro/timekeep_data_motion"
CALIBRATION_FILE = "/home/linaro/calibration_data_motion"


class RepeatTimer(threading.Timer):
    """
    class to implement a repeated task execution timer which calls
    mentioned function with given interval
    """
    def run(self):
        # code below will wait until self.interval to get executed
        while not self.finished.wait(self.interval):
            self.function(*self.args, **self.kwargs)


def number_check(number, logger):
    """
    Method to check PWM channel number is valid or not
    Args:
        number: pwm channel to be checked
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    if number not in (0, 1, 2, 3):
        print("Wrong pwm number")
        logger.error("Wrong pwm number")
        return -1
    return 0


def pwm_config(number, attr, val, logger):
    """
    Method to configure pwm channel
    Args:
        number: pwm channel to be configured
        attr: specific property of pwm channel to be configured
        val: value of property "attr" to be set
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    file_path = f"/sys/class/pwm/pwmchip{number}/pwm0/{attr}"
    if number_check(number, logger):
        return -1
    try:
        with open(file_path, 'w', encoding='utf-8') as fd:
            fd.write(val)
        print(f"Configured PWM{number} {attr} to {val}")
    except Exception as e:
        print(f"Error configuring PWM{number} {attr}: {e}")
        logger.error(f"Error configuring PWM{number} {attr}: {e}")
        return -1
    return 0


def pwm_export(number, logger):
    """
    Method to export particular pwm channel
    Args:
        number: pwm channel to be exported
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    pwm_path = f"/sys/class/pwm/pwmchip{number}/pwm0"
    if number_check(number, logger):
        return -1
    if not os.path.exists(pwm_path):  # if it does not exist, export it
        temp = f"/sys/class/pwm/pwmchip{number}/export"
        try:
            with open(temp, 'w', encoding='utf-8') as fd:
                fd.write("0")
            print(f"Exported PWM{number}")
        except Exception as e:
            print(f"Error exporting PWM{number}: {e}")
            logger.error(f"Error exporting PWM{number}: {e}")
            return -1
    return 0


def pwm_unexport(number, logger):
    """
    Method to unexport particular pwm channel
    Args:
        number: pwm channel to be unexported
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    pwm_path = f"/sys/class/pwm/pwmchip{number}/pwm0"
    if number_check(number, logger):
        return -1
    if os.path.exists(pwm_path):
        temp = f"/sys/class/pwm/pwmchip{number}/unexport"
        try:
            with open(temp, 'w', encoding='utf-8') as fd:
                fd.write("0")
            print(f"Unexported PWM{number}")
        except Exception as e:
            print(f"Error unexporting PWM{number}: {e}")
            logger.error(f"Error unexporting PWM{number}: {e}")
            return -1
    return 0


def pwm_set_polarity(number, polarity, logger):
    """
    Method to set polarity of pwm channel
    Args:
        number: pwm channel to be set
        polarity: polarity of pwm channel to be set (normal or inversed)
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    return pwm_config(number, "polarity", polarity, logger)


def pwm_set_period(number, period, logger):
    """
    Method to set period of pwm channel
    Args:
        number: pwm channel to be set
        period: period of pwm channel to be set (nanoseconds)
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    # Get current duty cycle
    duty_cycle_path = f"/sys/class/pwm/pwmchip{number}/pwm0/duty_cycle"
    try:
        with open(duty_cycle_path, 'r', encoding='utf-8') as duty_cycle_file:
            current_duty_cycle = int(duty_cycle_file.read())
    except Exception as e:
        print(f"Error reading current duty cycle: {e}")
        return -1
    # Check if duty cycle is greater than the new period
    if current_duty_cycle > int(period):
        pwm_set_duty_cycle(number, "0", logger)  # If greater, set duty cycle to 0
    # Set the new period
    return pwm_config(number, "period", period, logger)


def pwm_set_duty_cycle(number, duty_cycle, logger):
    """
    Method to set duty cycle of pwm channel
    Args:
        number: pwm channel to be set
        duty_cycle: duty cycle of pwm channel to be set (nanoseconds)
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    return pwm_config(number, "duty_cycle", duty_cycle, logger)


def pwm_enable(number, logger):
    """
    Method to enable pwm channel
    Args:
        number: pwm channel to be enabled
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    print("PWM enabled")
    return pwm_config(number, "enable", "1", logger)


def pwm_disable(number, logger):
    """
    Method to disable pwm channel
    Args:
        number: pwm channel to be disabled
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, 0 if successful
    """
    print("PWM disabled")
    return pwm_config(number, "enable", "0", logger)


def read_gpio(chip_pin, logger):
    """
    Method to read a GPIO pin
    Args:
        chip_pin: pin of chip to be read
        logger: logger instance to record errors/debug messages
    Returns: -1 if unsuccessful, actual value (0/1) if successful
    """
    try:
        if gpiod is None:
            raise RuntimeError("GPIO support unavailable on this platform")
        with gpiod.request_lines(
            f"/dev/gpiochip{chip_pin[0]}",
            consumer="read_input",
            config={
                chip_pin[1]: gpiod.LineSettings(direction=Direction.INPUT)},
        ) as request:
            pin_val = request.get_value(chip_pin[1])
            if pin_val == Value.ACTIVE:
                return 1
            return 0
    except Exception as err:
        print(f"Error while reading gpio pin val: {err}")
        logger.error(f"Error while reading gpio pin val: {err}", exc_info=True)
        return -1


def write_gpio(chip_pin, pin_val, logger):
    """
    Method to write to a GPIO pin
    Args:
        chip_pin: pin of chip to be written
        pin_val: pin value to be written
        logger: logger instance to record errors/debug messages
    Returns: 0 if unsuccessful, 1 if successful
    """
    try:
        with gpiod.request_lines(
            f"/dev/gpiochip{chip_pin[0]}",
            consumer="write_output",
            config={
                chip_pin[1]: gpiod.LineSettings(
                    direction=Direction.OUTPUT,
                    output_value=Value.INACTIVE
                )
            },
        ) as request:
            if pin_val == 1:
                request.set_value(chip_pin[1], Value.ACTIVE)
            else:
                request.set_value(chip_pin[1], Value.INACTIVE)
            return 1
    except Exception as err:
        print(f"Error while writing gpio pin val: {err}")
        logger.error(f"Error while writing gpio pin val: {err}", exc_info=True)
        return 0


def forward_actuator(logger):
    """
    Method to forward the actuator (apply brake)
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    write_gpio(ACT_EXT, 1, logger)


def retract_actuator(logger):
    """
    Method to retract the actuator (retract brake)
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    write_gpio(ACT_RET, 1, logger)


def stop_actuator(logger):
    """
    Method to stop the actuator (stop braking movement)
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    write_gpio(ACT_EXT, 0, logger)
    write_gpio(ACT_RET, 0, logger)


def get_sensors(logger):
    """
    Method to get inductive sensors feedbacks
    Args:
        logger: logger instance to record errors/debug messages
    Returns: string containing all sensors feedbacks (either 0 or 1)
    """
    # st = time.time()
    sensor_data = (
        f"{read_gpio(OC_TOP,logger)}{read_gpio(SLIT1,logger)}"
        f"{read_gpio(SLIT2,logger)}{read_gpio(OC_BOT,logger)}"
    )
    # print(f"sensor values: {sensor_data}")
    # print(f"ST: {time.time() - st}")
    # logger.debug(f"ST: {time.time() - st}")
    return sensor_data


def save_data(logger, filename, data):
    """
    Method to save data
    Args:
        logger: logger instance to record errors/debug messages
        filename: save data to file "filename" (CALIBRATION_FILE/LAST_STATE_FILE)
        data: data to be saved
    Returns: nothing
    """
    try:
        if filename == MOTION_TIME_LOGS:
            with open(filename, "a", encoding="utf-8") as data_file:
                data_file.write(data)
        else:
            # CALIBRATION_FILE/LAST_STATE_FILE
            with open(filename, "w", encoding="utf-8") as data_file:
                data_file.write(data)
    except Exception as error:
        print(error)
        logger.error(f"Unable to save {data} to {filename}: {error}", exc_info=True)


def save_current_time():
    """
    Method write  current time count (current_count - start_count) to TIMEKEEP_FILE
    Returns: nothing
    """
    try:
        current_count = time.perf_counter()
        with open(TIMEKEEP_FILE, "w", encoding="utf-8") as time_file:
            time_file.write(f"{current_count - START_COUNT} {global_var.DEV_STATE}")
    except Exception as error:
        print(f"Unable to save current time count: {error}")


def enable_pwm(period, direction, logger):
    """
    Method to enable pwm with given parameters
    Args:
        period: period of pwm
        direction: direction for movement
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    if direction == "downward":
        resp = write_gpio(MD_PHASE, 0, logger)  # open
    else:
        # up
        resp = write_gpio(MD_PHASE, 1, logger)  # close

    if resp:
        pwm_export(PWM_CHANNEL, logger)                       # Export
        pwm_set_period(PWM_CHANNEL, str(period), logger)      # period
        pwm_set_duty_cycle(PWM_CHANNEL, str(int(period / 2)), logger)   # duty
        pwm_set_polarity(PWM_CHANNEL, "normal", logger)       # polarity
        pwm_enable(PWM_CHANNEL, logger)
        print("Motion started")
        logger.debug("Motion started")
    else:
        print("Motion unable to start !")
        logger.debug("Motion unable to start !")


def stop_playback(logger):
    """
    Method to stop running audio playback (timeout 2 seconds)
    Args:
        logger: logger instance to record errors/debug messages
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
        logger.debug("playback stopped")


def door_open_time_based(logger):
    """
    Method to open the door using time base (currently only sensor feedback based)
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    global START_COUNT

    # factory defaults
    # calib_values = [3.5, 19.0, 24.0]
    new_calib_values = []
    state = 0
    START_COUNT = 0

    # # check if calibration file & data exists else use factory defaults
    # if os.path.isfile(CALIBRATION_FILE):
    #     if os.path.getsize(CALIBRATION_FILE):
    #         try:
    #             with open(CALIBRATION_FILE, "r") as calib_file:
    #                 calib_values_t = calib_file.readline().strip().split(" ")
    #             calib_values_t = [float(calib_values_t[i]) for i in range(len(calib_values_t))]
    #             if len(calib_values_t) == 3:
    #                 calib_values[0] = calib_values_t[0]
    #                 calib_values[1] = calib_values_t[1]
    #                 calib_values[2] = calib_values_t[2]
    #         except:
    #             logger.error("Unable to read CALIBRATION_FILE", exc_info=True)
    #     else:
    #         logger.error("CALIBRATION data absent - using factory defaults")
    # else:
    #     logger.error("CALIBRATION_FILE absent - using factory defaults")
    #
    # logger.debug(f"calib_values: {calib_values}")
    #
    # # check if timekeep file & data exists
    # if os.path.isfile(TIMEKEEP_FILE):
    #     if os.path.getsize(TIMEKEEP_FILE):
    #         try:
    #             with open(TIMEKEEP_FILE, "r") as tk_file:
    #                 tk_data = tk_file.readline().strip().split(" ")
    #                 if int(tk_data[1]) == global_var.STATE_OPENING:
    #                     start_count = float(tk_data[0])
    #                 else:
    #                     start_count = calib_values[2] - float(tk_data[0])
    #             print(f"start_count: {start_count}, timekeep_data: {tk_data}")
    #             logger.debug(f"start_count: {start_count}, timekeep_data: {tk_data}")
    #         except:
    #             # start_count = 0
    #             logger.error("Unable to read TIMEKEEP_FILE", exc_info=True)

    # # timeouts
    # slit1Val = calib_values[0]
    # slit2Val = calib_values[1]
    # botVal = calib_values[2]

    # sensor_values = get_sensors(logger)
    # logger.debug(f"Sensors: {sensor_values}")

    # # decide state from stored elaspsed time count
    # current_count = time.perf_counter()
    # if sensor_values == sensor_values_close:
    #     state = 0
    #     start_count = current_count
    # elif start_count >= botVal:
    #     state = 2
    #     print("bot State Error")
    # elif start_count < botVal-3:
    #     state = 0
    #     # subtract elapsed time count from current time count
    #     start_count = current_count - start_count + 1
    # else:
    #     state = 1
    #     # subtract elapsed time count from current time count
    #     start_count = current_count - start_count + 1
    #     # rotate motor downdwards with slow speed
    #     freq = START_PERIOD
    #     enable_pwm(START_PERIOD, "downward", logger)

    # print(f"current_count: {current_count}")
    # logger.debug(f"current_count: {current_count}")
    # print(f"start_count: {start_count}")
    # logger.debug(f"start_count: {start_count}")

    # clear last state
    save_data(logger, LAST_STATE_FILE, "")

    # start time keeping every 1 sec
    tmr_instance = RepeatTimer(1, save_current_time)
    tmr_instance.start()

    sensor_feedback_timeout = 0
    timeout = 0
    freq = 0

    if state == 0:
        print("open sequence 1")
        print("state 0")
        logger.debug("state 0")

        # now rotate motor downdwards slowly
        enable_pwm(START_PERIOD, "downward", logger)

        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

        # start_count = time.perf_counter()
        # print(f"T: {start_count}")
        # logger.debug(f"T: {start_count}")

        # slowest speed to fast
        freq = START_PERIOD
        print(f"Period: {freq}")
        logger.debug(f"Period: {freq}")
        steps = 20
        detected = 0
        factor = int((START_PERIOD - FAST_PERIOD)/steps)
        for _ in range(steps):
            current_count = time.perf_counter()
            timeout = current_count - START_COUNT
            freq -= factor
            pwm_set_period(PWM_CHANNEL, str(freq), logger)              # period
            pwm_set_duty_cycle(PWM_CHANNEL, str(int(freq / 2.0)), logger) # duty
            if global_var.OBSTACLE_PRESENT_SENSOR:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                break
            sensor_values = get_sensors(logger)
            if sensor_values == SENSOR_VALUES_OPEN:
                print(f"T: {current_count}")
                logger.debug(f"T: {current_count}")
                print(f"timeout: {timeout}")
                logger.debug(f"timeout: {timeout}")
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                print(f"open feedback received: {sensor_values}")
                logger.debug(f"open feedback received: {sensor_values}")
                break
            # if sensor_values == sensor_values_slit1:
            #     if not detected:
            #         print(f"T: {current_count}")
            #         logger.debug(f"T: {current_count}")
            #         print(f"timeout: {timeout}")
            #         logger.debug(f"timeout: {timeout}")
            #         print("Slit1 top detected !")
            #         logger.debug("Slit1 top detected !")
            #         detected = 1
            time.sleep(0.1)

        current_count = time.perf_counter()
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        timeout = current_count - START_COUNT
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")
        print(f"Period: {freq}")
        logger.debug(f"Period: {freq}")

        # pwm_disable(pwm_channel, logger)        # for distance measurement
        # state = 2                               # for distance measurement

        # fast speed continue until timeout
        # detected1 = 0
        detected2 = 0
        timeout = time.perf_counter() - START_COUNT
        while state == 0:
            if global_var.OBSTACLE_PRESENT_SENSOR:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                break
            sensor_values = get_sensors(logger)
            if sensor_values == SENSOR_VALUES_OPEN:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                print(f"open feedback received: {sensor_values}")
                logger.debug(f"open feedback received: {sensor_values}")
                break
            if sensor_values == SENSOR_VALUES_SLIT2:
                if not detected2:
                    print(f"T: {current_count}")
                    logger.debug(f"T: {current_count}")
                    print(f"timeout: {timeout}")
                    logger.debug(f"timeout: {timeout}")
                    print("Slit2 bot detected !")
                    logger.debug("Slit2 bot detected !")
                    # detected2 = 1
                    break
            # if sensor_values == sensor_values_slit1:
            #     if not detected1:
            #         print(f"T: {current_count}")
            #         logger.debug(f"T: {current_count}")
            #         print(f"timeout: {timeout}")
            #         logger.debug(f"timeout: {timeout}")
            #         print("Slit1 top detected !")
            #         logger.debug("Slit1 top detected !")
            #         detected1 = 1
            #         if global_var.calibrate_motion:
            #             new_calib_values.append(f"{timeout}")
            time.sleep(0.05)
            current_count = time.perf_counter()
            timeout = current_count - START_COUNT

        if global_var.CALIBRATE_MOTION:
            new_calib_values.append(f"{timeout}")
        current_count = time.perf_counter()
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        timeout = current_count - START_COUNT
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

        # fast to slowest
        if global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
        not sensor_feedback_timeout and state != 2:
            freq = FAST_PERIOD
            print(f"Period: {freq}")
            logger.debug(f"Period: {freq}")
            steps = 20
            # detected = 0
            factor = int((START_PERIOD - FAST_PERIOD)/steps)
            for _ in range(steps):
                timeout = time.perf_counter() - START_COUNT
                freq += factor
                pwm_set_period(PWM_CHANNEL, str(freq), logger)              # period
                pwm_set_duty_cycle(PWM_CHANNEL, str(int(freq / 2.0)), logger) # duty
                if global_var.OBSTACLE_PRESENT_SENSOR:
                    pwm_disable(PWM_CHANNEL, logger)
                    state = 2
                    break
                sensor_values = get_sensors(logger)
                if sensor_values == SENSOR_VALUES_OPEN:
                    pwm_disable(PWM_CHANNEL, logger)
                    state = 2
                    print(f"T: {current_count}")
                    logger.debug(f"T: {current_count}")
                    print(f"timeout: {timeout}")
                    logger.debug(f"timeout: {timeout}")
                    print(f"open feedback received: {sensor_values}")
                    logger.debug(f"open feedback received: {sensor_values}")
                    break
                # if sensor_values == sensor_values_slit2:
                #     if not detected:
                #         print(f"T: {current_count}")
                #         logger.debug(f"T: {current_count}")
                #         print(f"timeout: {timeout}")
                #         logger.debug(f"timeout: {timeout}")
                #         print("Slit2 bot detected !")
                #         logger.debug("Slit2 bot detected !")
                #         detected = 1
                #         break
                time.sleep(0.1) #(0.15)

            if state != 2:
                state = 1

        current_count = time.perf_counter()
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        timeout = current_count - START_COUNT
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

    if state == 1:
        print("state 1")
        logger.debug("state 1")
        # timeout for end position detection
        if global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
        not sensor_feedback_timeout:
            print(f"Period: {freq}")
            logger.debug(f"Period: {freq}")
            # botVal_upper = botVal + (botVal * 0.05)  # 5% tolerance
            # logger.debug(f"botVal_upper: {botVal_upper}")
            detected = 0
            # detected_slit = 0
            while 1:
                sensor_values = get_sensors(logger)
                current_count = time.perf_counter()
                # timeout = current_count - start_count
                # if timeout >= botVal_upper and not global_var.calibrate_motion:
                #     print(f"T: {current_count}")
                #     logger.debug(f"T: {current_count}")
                #     print(f"timeout: {timeout}")
                #     logger.debug(f"timeout: {timeout}")
                #     print("bot timeout")
                #     logger.error("bot timeout")
                #     sensor_feedback_timeout = 1
                #     break
                if sensor_values == SENSOR_VALUES_OPEN:
                    detected += 1
                    if detected >= 2:
                        with open(TIMEKEEP_FILE, 'w', encoding='utf-8') as tk_file:
                            tk_file.close()    # clear the contents
                        logger.debug(f"Sensors: {sensor_values}")
                        print(f"T: {current_count}")
                        logger.debug(f"T: {current_count}")
                        print(f"timeout: {timeout}")
                        logger.debug(f"timeout: {timeout}")
                        print("limit bot detected")
                        logger.info("limit bot detected")
                        break
                if global_var.OBSTACLE_PRESENT_SENSOR:
                    pwm_disable(PWM_CHANNEL, logger)
                    break
                # if sensor_values == sensor_values_slit2:
                #     if not detected_slit:
                #         print(f"T: {current_count}")
                #         logger.debug(f"T: {current_count}")
                #         print(f"timeout: {timeout}")
                #         logger.debug(f"timeout: {timeout}")
                #         print("Slit2 bot detected !")
                #         logger.debug("Slit2 bot detected !")
                #         detected_slit = 1
                # time.sleep(0.01)

        if global_var.CALIBRATE_MOTION:
            new_calib_values.append(f"{timeout}")
        save_data(logger, MOTION_TIME_LOGS, f"{timeout} openT\n")
        save_data(logger, LAST_STATE_FILE, "open")  # save last state

    current_count = time.perf_counter()
    print(f"T: {current_count}")
    logger.debug(f"T: {current_count}")
    timeout = current_count - START_COUNT
    print(f"timeout: {timeout}")
    logger.debug(f"timeout: {timeout}")
    print("state 2")
    logger.debug("state 2")

    pwm_disable(PWM_CHANNEL, logger)
    tmr_instance.cancel()       # stop time keeping
    print("Motion stopped")
    logger.debug("Motion stopped")
    global_var.CONTINUOUS_DETECTION_ENABLE = 0
    stop_playback(logger)

    if global_var.CALIBRATE_MOTION:
        return new_calib_values
    return  []


def door_close_time_based(logger):
    """
    Method to close the door using time base (currently only sensor feedback based)
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    global START_COUNT

    # factory defaults
    # calib_values = [3.5, 19.0, 24.0]
    new_calib_values = []
    state = 0
    START_COUNT = 0

    # # check if calibration file & data exists
    # if os.path.isfile(CALIBRATION_FILE):
    #     if os.path.getsize(CALIBRATION_FILE):
    #         try:
    #             with open(CALIBRATION_FILE, "r") as calib_file:
    #                 calib_values_t = calib_file.readline().strip().split(" ")
    #             calib_values_t = [float(calib_values_t[i]) for i in range(len(calib_values_t))]
    #             if len(calib_values_t) == 3:
    #                 calib_values[0] = calib_values_t[0]
    #                 calib_values[1] = calib_values_t[1]
    #                 calib_values[2] = calib_values_t[2]
    #         except:
    #             logger.error("Unable to read CALIBRATION_FILE", exc_info=True)
    #     else:
    #         logger.error("CALIBRATION data absent - using factory defaults")
    # else:
    #     logger.error("CALIBRATION_FILE absent - using factory defaults")
    #
    # logger.debug(f"calib_values: {calib_values}")
    #
    # # check if timekeep file & data exists
    # if os.path.isfile(TIMEKEEP_FILE):
    #     if os.path.getsize(TIMEKEEP_FILE):
    #         try:
    #             with open(TIMEKEEP_FILE, "r") as tk_file:
    #                 tk_data = tk_file.readline().strip().split(" ")
    #                 if int(tk_data[1]) == global_var.STATE_CLOSING:
    #                     start_count = float(tk_data[0])
    #                 else:
    #                     start_count = calib_values[2] - float(tk_data[0])
    #             print(f"start_count: {start_count}, timekeep_data: {tk_data}")
    #             logger.debug(f"start_count: {start_count}, timekeep_data: {tk_data}")
    #         except:
    #             start_count = 0
    #             logger.error("Unable to read TIMEKEEP_FILE", exc_info=True)

    # timeouts
    # slit2Val = calib_values[0]
    # slit1Val = calib_values[1]
    # topVal = calib_values[2]

    # sensor_values = get_sensors(logger)
    # logger.debug(f"Sensors: {sensor_values}")

    # # decide state from stored elaspsed time count
    # current_count = time.perf_counter()
    # if sensor_values == sensor_values_open: # normal condition
    #     state = 0
    #     start_count = current_count
    # elif start_count >= topVal:
    #     state = 2
    #     print("top State Error")
    # elif start_count < topVal-3:
    #     state = 0
    #     # subtract elapsed time count from current time count
    #     start_count = current_count - start_count + 1
    # else:
    #     state = 1
    #     # subtract elapsed time count from current time count
    #     start_count = current_count - start_count + 1
    #     # now rotate motor updwards slowly
    #     freq = START_PERIOD
    #     enable_pwm(START_PERIOD, "upward", logger)

    # print(f"current_count: {current_count}")
    # logger.debug(f"current_count: {current_count}")
    # print(f"start_count: {start_count}")
    # logger.debug(f"start_count: {start_count}")

     # clear last state
    save_data(logger, LAST_STATE_FILE, "")

    # start time keeping every 1 sec
    tmr_instance = RepeatTimer(1, save_current_time)
    tmr_instance.start()

    sensor_feedback_timeout = 0
    timeout = 0
    freq = 0

    if state == 0:
        print("close sequence 1")
        print("state 0")
        logger.debug("state 0")

        # now rotate motor updwards slowly
        enable_pwm(START_PERIOD, "upward", logger)

        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

        # start_count = time.perf_counter()
        # print(f"T: {start_count}")
        # logger.debug(f"T: {start_count}")

        # no speed to fast
        freq = START_PERIOD
        print(f"Period: {freq}")
        logger.debug(f"Period: {freq}")
        steps = 20
        # detected = 0
        factor = int((START_PERIOD - FAST_PERIOD)/steps)
        for _ in range(steps):
            current_count = time.perf_counter()
            timeout = current_count - START_COUNT
            freq -= factor
            pwm_set_period(PWM_CHANNEL, str(freq), logger)              # period
            pwm_set_duty_cycle(PWM_CHANNEL, str(int(freq / 2.0)), logger) # duty
            if global_var.OBSTACLE_PRESENT_SENSOR:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                break
            sensor_values = get_sensors(logger)
            if sensor_values == SENSOR_VALUES_CLOSE:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                print(f"T: {current_count}")
                logger.debug(f"T: {current_count}")
                print(f"timeout: {timeout}")
                logger.debug(f"timeout: {timeout}")
                print(f"close feedback received: {sensor_values}")
                logger.debug(f"close feedback received: {sensor_values}")
                break
            # if sensor_values == sensor_values_slit2:
            #     if not detected:
            #         print(f"T: {current_count}")
            #         logger.debug(f"T: {current_count}")
            #         print(f"timeout: {timeout}")
            #         logger.debug(f"timeout: {timeout}")
            #         print("Slit2 bot detected !")
            #         logger.debug("Slit2 bot detected !")
            #         detected = 1
            time.sleep(0.1)

        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")
        print(f"Period: {freq}")
        logger.debug(f"Period: {freq}")

        # pwm_disable(pwm_channel, logger)        # for distance measurement
        # state = 2                               # for distance measurement

        detected1 = 0
        # detected2 = 0
        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        while state == 0:    # 17.5 sec
            if global_var.OBSTACLE_PRESENT_SENSOR:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                break
            sensor_values = get_sensors(logger)
            if sensor_values == SENSOR_VALUES_CLOSE:
                pwm_disable(PWM_CHANNEL, logger)
                state = 2
                print(f"T: {current_count}")
                logger.debug(f"T: {current_count}")
                print(f"timeout: {timeout}")
                logger.debug(f"timeout: {timeout}")
                print(f"close feedback received: {sensor_values}")
                logger.debug(f"close feedback received: {sensor_values}")
                break
            # if sensor_values == sensor_values_slit2:
            #     if not detected2:
            #         print(f"T: {current_count}")
            #         logger.debug(f"T: {current_count}")
            #         print(f"timeout: {timeout}")
            #         logger.debug(f"timeout: {timeout}")
            #         print("Slit2 bot detected !")
            #         logger.debug("Slit2 bot detected !")
            #         detected2 = 1
            #         if global_var.calibrate_motion:
            #             new_calib_values.append(f"{timeout}")
            #         break
            if sensor_values == SENSOR_VALUES_SLIT1:
                if not detected1:
                    print(f"T: {current_count}")
                    logger.debug(f"T: {current_count}")
                    print(f"timeout: {timeout}")
                    logger.debug(f"timeout: {timeout}")
                    print("Slit1 top detected !")
                    logger.debug("Slit1 top detected !")
                    # disable object detection now
                    print("Disabling internal object detection")
                    logger.info("Disabling internal object detection")
                    global_var.BYPASS_OBSTACLE_DETECTION = 1
                    global_var.CONTINUOUS_DETECTION_ENABLE = 0
                    global_var.CHECK_OBSTACLE = 0
                    global_var.CHECK_NOW = 0
                    # detected1 = 1
                    break
            time.sleep(0.05)
            current_count = time.perf_counter()
            timeout = current_count - START_COUNT

        if global_var.CALIBRATE_MOTION:
            new_calib_values.append(f"{timeout}")
        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

        # # if timeout >= slit1Val:
        # if detected1:
        #     # disable object detection now
        #     print("Disabling internal object detection")
        #     logger.info("Disabling internal object detection")
        #     global_var.bypass_obstacle_detection = 1
        #     global_var.continuous_detection_enable = 0
        #     global_var.check_obstacle = 0
        #     global_var.check_now = 0

        # fast to slowest
        if global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
        not sensor_feedback_timeout:
            freq = FAST_PERIOD
            print(f"Period: {freq}")
            logger.debug(f"Period: {freq}")
            steps = 20 # 5
            # detected = 0
            factor = int((START_PERIOD - FAST_PERIOD)/steps)
            for _ in range(steps):
                current_count = time.perf_counter()
                timeout = current_count - START_COUNT
                freq += factor
                pwm_set_period(PWM_CHANNEL, str(freq), logger)              # period
                pwm_set_duty_cycle(PWM_CHANNEL, str(int(freq / 2.0)), logger) # duty
                time.sleep(0.1) #(0.15)
                if global_var.OBSTACLE_PRESENT_SENSOR:
                    pwm_disable(PWM_CHANNEL, logger)
                    state = 2
                    break
                sensor_values = get_sensors(logger)
                if sensor_values == SENSOR_VALUES_CLOSE:
                    pwm_disable(PWM_CHANNEL, logger)
                    state = 2
                    print(f"T: {current_count}")
                    logger.debug(f"T: {current_count}")
                    print(f"timeout: {timeout}")
                    logger.debug(f"timeout: {timeout}")
                    print(f"close feedback received: {sensor_values}")
                    logger.debug(f"close feedback received: {sensor_values}")
                    break
                # if sensor_values == sensor_values_slit1:
                #     if not detected:
                #         print(f"T: {current_count}")
                #         logger.debug(f"T: {current_count}")
                #         print(f"timeout: {timeout}")
                #         logger.debug(f"timeout: {timeout}")
                #         print("Slit1 top detected !")
                #         logger.debug("Slit1 top detected !")
                #         detected = 1

            if state != 2:
                state = 1

        current_count = time.perf_counter()
        timeout = current_count - START_COUNT
        print(f"T: {current_count}")
        logger.debug(f"T: {current_count}")
        print(f"timeout: {timeout}")
        logger.debug(f"timeout: {timeout}")

    if state == 1:
        print("state 1")
        logger.debug("state 1")
        # timeout for end position detection
        if global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
        not sensor_feedback_timeout:
            print(f"Period: {freq}")
            logger.debug(f"Period: {freq}")
            # topVal_upper = topVal + (topVal * 0.05)  # 5% tolerance
            # logger.debug(f"topVal_upper: {topVal_upper}")
            detected = 0
            while 1:
                sensor_values = get_sensors(logger)
                current_count = time.perf_counter()
                # timeout = current_count - start_count
                # if timeout >= topVal_upper and not global_var.calibrate_motion:
                #     print(f"T: {current_count}")
                #     logger.debug(f"T: {current_count}")
                #     print(f"timeout: {timeout}")
                #     logger.debug(f"timeout: {timeout}")
                #     print("top timeout")
                #     logger.error("top timeout")
                #     sensor_feedback_timeout = 1
                #     break
                if sensor_values == SENSOR_VALUES_CLOSE:
                    detected += 1
                    if detected >= 2:
                        with open(TIMEKEEP_FILE, 'w', encoding='utf-8') as tk_file:
                            tk_file.close()    # clear the contents
                        logger.debug(f"Sensors: {sensor_values}")
                        print(f"T: {current_count}")
                        logger.debug(f"T: {current_count}")
                        print(f"timeout: {timeout}")
                        logger.debug(f"timeout: {timeout}")
                        print("limit top detected")
                        logger.info("limit top detected")
                        break
                if global_var.OBSTACLE_PRESENT_SENSOR:
                    pwm_disable(PWM_CHANNEL, logger)
                    break
                # if sensor_values == sensor_values_slit1:
                #     if not detected:
                #         print(f"T: {current_count}")
                #         logger.debug(f"T: {current_count}")
                #         print(f"timeout: {timeout}")
                #         logger.debug(f"timeout: {timeout}")
                #         print("Slit1 top detected !")
                #         logger.debug("Slit1 top detected !")
                #         detected = 1
                # time.sleep(0.01)

        if global_var.CALIBRATE_MOTION:
            new_calib_values.append(f"{timeout}")
        save_data(logger, MOTION_TIME_LOGS, f"{timeout} closeT\n")
        save_data(logger, LAST_STATE_FILE, "close")  # save last state

    current_count = time.perf_counter()
    print(f"T: {current_count}")
    logger.debug(f"T: {current_count}")
    timeout = current_count - START_COUNT
    print(f"timeout: {timeout}")
    logger.debug(f"timeout: {timeout}")
    print("state 2")
    logger.debug("state 2")

    pwm_disable(PWM_CHANNEL, logger)
    tmr_instance.cancel()       # stop time keeping
    print("Motion stopped")
    logger.debug("Motion stopped")
    if global_var.BYPASS_OBSTACLE_DETECTION:
        global_var.OBSTACLE_PRESENT_SENSOR = 0
    global_var.BYPASS_OBSTACLE_DETECTION = 0
    global_var.CONTINUOUS_DETECTION_ENABLE = 0
    stop_playback(logger)

    if global_var.CALIBRATE_MOTION:
        return new_calib_values
    return []


class MotorControl(Thread):
    """
    class to control motor movement
    """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger

    def run(self):
        logger = self.logger
        logger.info("Motor Control thread started")

        try:
            pwm_disable(0, logger)
            pwm_disable(1, logger)
        except Exception as error:
            logger.error(f"Unable to disable PWM channels: {error}")

        while True:
            try:
                # powered on ?
                if global_var.POWER_ON:
                    # opening state ?
                    if global_var.DEV_STATE == global_var.STATE_OPENING:
                        timeout = 0
                        if global_var.BYPASS_OBSTACLE_DETECTION == 1:
                            print("Do not check for obstacle while opening")
                            logger.debug("Do not check for obstacle while opening")
                            global_var.SEND_OBSTACLE_RESPONSE = 0
                        else:
                            # pass
                            # check for obstacle
                            print("Check for obstacle while opening")
                            logger.debug("Check for obstacle while opening")

                            global_var.OBSTACLE_PRESENT = 0
                            global_var.CONTINUOUS_DETECTION_ENABLE = 0
                            global_var.CHECK_NOW = 0
                            global_var.CHECK_OBSTACLE = 2
                            timeout = 0
                            while global_var.CHECK_OBSTACLE == 2:
                                time.sleep(0.1)
                                timeout += 1
                                if timeout > 30:
                                    print("Unable to get response")
                                    logger.error("Unable to get response")
                                    break
                        # if no obstacle, go for open sequence
                        if global_var.OBSTACLE_PRESENT_SENSOR == 0 and \
                        (timeout <= 30 or global_var.BYPASS_OBSTACLE_DETECTION):
                            # open sequence
                            if global_var.BYPASS_OBSTACLE_DETECTION == 0:
                                # pass
                                global_var.CONTINUOUS_DETECTION_ENABLE = 1
                            print("Obstacle absent - go for door opening")
                            logger.debug("Obstacle absent - go for door opening")

                            # open sequence
                            global_var.PLAY_AUDIO = "OPENING" # play audio
                            logger.debug("play opening sound")

                            door_open_time_based(logger)

                            global_var.BYPASS_OBSTACLE_DETECTION = 0

                            if global_var.OBSTACLE_PRESENT_SENSOR and \
                            global_var.BYPASS_OBSTACLE_DETECTION == 0:
                                global_var.OBSTACLE_PRESENT_SENSOR = 0
                                # send obstacle present error
                                global_var.SEND_OBSTACLE_RESPONSE = 1

                            sensor_values = get_sensors(logger)
                            logger.debug(f"Sensors: {sensor_values}")
                            if sensor_values == SENSOR_VALUES_OPEN:
                                print("calibrate camera again")
                                logger.info("calibrate camera again")
                                apply_white_for_camera(logger)
                                global_var.UPDATE = 1
                                global_var.calibrate_camera = 1
                                global_var.DEV_STATE = global_var.STATE_OPEN
                            else:
                                global_var.DEV_STATE = global_var.STATE_CLOSE
                        else:
                            global_var.OBSTACLE_PRESENT_SENSOR = 0
                            # send obstacle present error
                            global_var.SEND_OBSTACLE_RESPONSE = 1
                            global_var.DEV_STATE = global_var.STATE_CLOSE
                        global_var.SEND_STATUS = 1

                    # closing state ?
                    elif global_var.DEV_STATE == global_var.STATE_CLOSING:
                        timeout = 0
                        sensor_values = get_sensors(logger)
                        logger.debug(f"Sensors: {sensor_values}")
                        if global_var.BYPASS_OBSTACLE_DETECTION == 1:
                            print("Do not check for obstacle before closing")
                            logger.debug("Do not check for obstacle before closing")
                            global_var.SEND_OBSTACLE_RESPONSE = 0
                        else:
                            # pass
                            if sensor_values == SENSOR_VALUES_OPEN:
                                # check for obstacle above & below footrest
                                print("Check for obstacle before closing - whole area")
                                logger.debug("Check for obstacle before closing - whole area")

                                # enable camera detection
                                global_var.obstacle_present_camera = 0
                                global_var.check_obstacle_camera = 1
                                print("Camera detection enabled")
                                logger.debug("Camera detection enabled")

                                # enable sensor detection
                                global_var.OBSTACLE_PRESENT_SENSOR = 0
                                global_var.CHECK_NOW = 0
                                global_var.CHECK_OBSTACLE = 1
                                print("Sensor detection enabled")
                                logger.debug("Sensor detection enabled")
                                timeout = 0
                                while 1:
                                    time.sleep(0.1)
                                    if global_var.obstacle_present_camera:
                                        print("obstacle detected by camera")
                                        logger.debug("obstacle detected by camera")
                                        break
                                    if global_var.OBSTACLE_PRESENT_SENSOR:
                                        print("obstacle detected by sensors")
                                        logger.debug("obstacle detected by sensors")
                                        break
                                    if (
                                        global_var.check_obstacle_camera == 0 and
                                        global_var.CHECK_OBSTACLE == 0
                                    ):
                                        print("no obstacle detected by sensors or camera")
                                        logger.debug("no obstacle detected by sensors or camera")
                                        break
                                    # add timeout too
                                    timeout+=1
                                    if timeout > 60:
                                        print("no response - timeout")
                                        logger.debug("no response - timeout")
                                        break
                            else:
                                # check for nearby obstacle below footrest
                                print("Check for obstacle before closing - limited area")
                                logger.debug("Check for obstacle before closing - limited area")
                                global_var.CHECK_NOW = 0
                                global_var.CHECK_OBSTACLE = 3
                                timeout = 0
                                while global_var.CHECK_OBSTACLE:
                                    time.sleep(0.1)
                                    timeout += 1
                                    if timeout > 60:
                                        print("no response - timeout")
                                        logger.debug("no response - timeout")
                                        break

                        # turn off internal lights if no obstacle present
                        if (
                            global_var.obstacle_present_camera == 0 and
                            global_var.OBSTACLE_PRESENT_SENSOR == 0
                        ):
                            per_led_bytes = 12
                            global_var.LED_PATTERN1 = "*01" + "0" * (22 * per_led_bytes) + "#"
                            global_var.LED_PATTERN2 = "*02" + "0" * (8 * per_led_bytes) + "#"
                            global_var.LED_PATTERN3 = "*03" + "0" * (22 * per_led_bytes) + "#"
                            global_var.LED_PATTERN6 = "*06" + "0" * (22 * per_led_bytes) + "#"
                            global_var.LED_PATTERN7 = "*07" + "0" * (8 * per_led_bytes) + "#"
                            global_var.LED_PATTERN8 = "*08" + "0" * (22 * per_led_bytes) + "#"
                            global_var.UPDATE = 1

                        # if no obstacle, go for close sequence
                        if (
                            global_var.OBSTACLE_PRESENT_SENSOR == 0 and
                            global_var.obstacle_present_camera == 0 and
                            (timeout <= 60 or global_var.BYPASS_OBSTACLE_DETECTION)
                        ):
                            # close sequence
                            if global_var.BYPASS_OBSTACLE_DETECTION == 0:
                                # pass
                                global_var.CONTINUOUS_DETECTION_ENABLE = 1
                            print("Obstacle absent - go for door closing")
                            logger.debug("Obstacle absent - go for door closing")
                            #time.sleep(5)
                            global_var.PLAY_AUDIO = "CLOSING" # play audio
                            logger.debug("play closing sound")

                            door_close_time_based(logger)

                            global_var.BYPASS_OBSTACLE_DETECTION = 0

                            if (
                                global_var.OBSTACLE_PRESENT_SENSOR or
                                global_var.obstacle_present_camera and
                                global_var.BYPASS_OBSTACLE_DETECTION == 0
                            ):
                                # global_var.obstacle_present_sensor = 0
                                # global_var.obstacle_present_camera = 0
                                # send obstacle present error
                                global_var.SEND_OBSTACLE_RESPONSE = 2

                            sensor_values = get_sensors(logger)
                            logger.debug(f"Sensors: {sensor_values}")
                            if sensor_values == SENSOR_VALUES_OPEN:
                                global_var.DEV_STATE = global_var.STATE_OPEN
                            else:
                                global_var.DEV_STATE = global_var.STATE_CLOSE
                                # retract brakes/actuator
                                retract_actuator(logger)
                                time.sleep(3)
                                # count = 0
                                # feedback_received = 0
                                # while count < 300:  # 3 seconds over ?
                                #     # check actuator feedback
                                #     resp = ioexp.actuator_feedback()
                                #     if resp == 0:
                                #         feedback_received = 1
                                #     time.sleep(0.01)
                                #     count += 1
                                stop_actuator(logger)
                        else:
                            global_var.CHECK_NOW = 0
                            global_var.CHECK_OBSTACLE = 0
                            global_var.CONTINUOUS_DETECTION_ENABLE = 0
                            # global_var.obstacle_present_sensor = 0
                            # global_var.obstacle_present_camera = 0
                            # send obstacle present error
                            global_var.SEND_OBSTACLE_RESPONSE = 2
                            global_var.DEV_STATE = global_var.STATE_OPEN
                        global_var.SEND_STATUS = 1

                    # Calibration Mode
                    elif global_var.CALIBRATE_MOTION:
                        data1 = []
                        data2 = []
                        # check current machine state
                        if global_var.DEV_STATE == global_var.STATE_OPEN:
                            data2 = door_close_time_based(logger)
                            print(data2)
                            time.sleep(2)
                            data1 = door_open_time_based(logger)
                            print(data1)
                        else:
                            data1 = door_open_time_based(logger)
                            print(data1)
                            time.sleep(2)
                            data2 = door_close_time_based(logger)
                            print(data2)
                        if data1 and data2:
                            # calculate avg of timings for all sensors
                            # with open(CALIBRATION_FILE, "r") as calib_file:
                            #     calib_data_str = calib_file.read()
                            # calib_data = calib_data_str.split("\n")
                            data3 = [0, 0, 0]
                            for i in range(3):
                                data3[i] = str((float(data1[i]) + float(data2[i]))/2)
                            new_data = f"{data3[0]} {data3[1]} {data3[2]}"
                            print(new_data)
                            save_data(logger, CALIBRATION_FILE, new_data)
                            print("Calibration done for motion !!")
                            logger.info("Calibration done for motion !!")
                        else:
                            print("Calibration not done for motion !!")
                            logger.info("Calibration not done for motion !!")
                        global_var.CALIBRATE_MOTION = 0
                else:
                    # any state other than open or close
                    if global_var.POWER_CYCLE_RESET:
                        # check if last_state_file exists
                        if os.path.isfile(LAST_STATE_FILE):
                            # no last state data present ?
                            if not os.path.getsize(LAST_STATE_FILE):
                                print("Restoring to Open state after pwr rst")
                                logger.info("Restoring to Open state after pwr rst")
                                # door_open_time_based(logger)
                        global_var.POWER_CYCLE_RESET = 0

                time.sleep(0.1) # enable this when motor rotation is disabled

            except Exception as err:
                logger.error(f"MotorControl thread error: {err}", exc_info=True)
                time.sleep(1)
