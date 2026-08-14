"""
Filename: io_expander.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: i2c communication thread - controls cmos audio switch
and an io expander used for increasing number of I/Os
"""

try:
    from smbus import SMBus  # pylint: disable=import-error
except ImportError:
    class SMBus:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            raise RuntimeError("smbus is not available on this platform")

BUS5 = 5 #SMBus(5)      # i2c-5 (U16 MCP23008)
BUS2 = 2 #SMBus(2)      # i2c-2 (Audio)
U16_ADDR = 0x20         # U16 MCP23008 I/O expander (0 1 0 0 A2 A1 A0 R/W)
U7_ADDR = 0x48          # U7 audio switch (0 1 0 0 1 0 0 0)
PORT_REG = 0x09         # Port (GPIO) register
DIR_REG = 0x00          # I/O dir ctrl register

# audio channel map U7 : i2c-2
BLE_INTERNAL_RIGHT = 0x02
SBC_INTERNAL_RIGHT = 0x01
BLE_EXTERNAL_RIGHT = 0x20
SBC_EXTERNAL_RIGHT = 0x10
BLE_INTERNAL_LEFT = 0x80
SBC_INTERNAL_LEFT = 0x40
BLE_EXTERNAL_LEFT = 0x08
SBC_EXTERNAL_LEFT = 0x04

# pin maps U16 : i2c-5
GP6 = 8
GP5 = 7
GP4 = 4
GP3 = 5
GP2 = 4
GP1 = 3
ACTUATOR_FDBCK = 2
STM32_SW_RST = 1


def io_init():
    """
    Initialise the cmos audio switch on i2c-2.
    Initialise IO expander if present on i2c-5.
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        # BUS = SMBus(BUS5)
        # # GP7~2, GP1:ACT_FB, GP0:CTRL_BD_RST
        # BUS.write_byte_data(U16_ADDR, DIR_REG, 0xff)    # GP7~0: all i/p
        # BUS.close()
        # Audio switch init
        bus = SMBus(BUS2)
        bus.write_byte(U7_ADDR, 0)  # disable all speakers at power-up
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def set_mcp_pin(pin, bus_id, device_address):
    """
    Method to set IO expander pin state to high
    Args:
        pin: IO expander pin to set
        bus_id: IO expander i2c bus id
        device_address: IO expander i2c device address
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(bus_id)
        if pin == "all":
            bus.write_byte_data(device_address, PORT_REG, 0xFF) # Set outputs
        elif (pin <= 8) and (pin != 0):
            old_data = bus.read_byte_data(device_address, PORT_REG)
            byte = 0x01 << (pin - 1)
            byte = old_data | byte
            bus.write_byte_data(device_address, PORT_REG, byte) # Set specified output
        else:
            print ("Pin out of range")
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def reset_mcp_pin(pin, bus_id, device_address):
    """
    Method to set IO expander pin state to low
    Args:
        pin: IO expander pin to reset
        bus_id: IO expander i2c bus id
        device_address: IO expander i2c device address
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(bus_id)
        if pin == "all":
            bus.write_byte_data(device_address, PORT_REG, 0) # Reset outputs
        elif (pin <= 8) and (pin != 0):
            old_data = bus.read_byte_data(device_address, PORT_REG)
            byte = 0x01 << (pin-1)
            byte = ~byte
            byte = old_data & byte
            bus.write_byte_data(device_address, PORT_REG, byte) # Reset specified output
        else:
            print ("Pin out of range")
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def get_mcp_pin(pin, bus_id, device_address):
    """
    Method to read IO expander pin state
    Args:
        pin: IO expander pin to read
        bus_id: IO expander i2c bus id
        device_address: IO expander i2c device address
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(bus_id)
        if pin == "all":
            status = bus.read_byte_data(device_address, PORT_REG)
        elif (pin <= 8) and (pin != 0):
            status = bus.read_byte_data(device_address, PORT_REG)
            status &= 0x01 << (pin-1)   # mask all bits except for specified pin
            status = status >> (pin-1)  # shift status bit at end position
        else:
            print("Pin out of range")
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def enable_all_audio():
    """
    Method to enable all audio channels (SBC + Bluetooth)
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(BUS2)
        bus.write_byte(U7_ADDR, 0xFF)
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def disable_audio():
    """
    Method to disable all audio channels (SBC + Bluetooth)
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(BUS2)
        bus.write_byte(U7_ADDR, 0)
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def enable_bluetooth_audio(loc):
    """
    Method to enable only bluetooth audio channels
    Args:
        loc: INTERNAL/EXTERNAL/BOTH bluetooth channels
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(BUS2)
        if loc=="INTERNAL":
            bus.write_byte(U7_ADDR, BLE_INTERNAL_LEFT | BLE_INTERNAL_RIGHT)
        elif loc=="EXTERNAL":
            bus.write_byte(U7_ADDR, BLE_EXTERNAL_LEFT | BLE_EXTERNAL_RIGHT)
        else:
            bus.write_byte(
                U7_ADDR,
                BLE_INTERNAL_LEFT | BLE_INTERNAL_RIGHT | BLE_EXTERNAL_LEFT | BLE_EXTERNAL_RIGHT
            )
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def enable_sbc_audio(loc):
    """
    Method to enable only SBC audio channels
    Args:
        loc: INTERNAL/EXTERNAL/BOTH sbc channels
    Returns: 0 if successful, -1 if unsuccessful
    """
    status = 0
    try:
        bus = SMBus(BUS2)
        if loc=="INTERNAL":
            bus.write_byte(U7_ADDR, SBC_INTERNAL_LEFT | SBC_INTERNAL_RIGHT)
        elif loc=="EXTERNAL":
            bus.write_byte(U7_ADDR, SBC_EXTERNAL_LEFT | SBC_EXTERNAL_RIGHT)
        else:
            bus.write_byte(
                U7_ADDR,
                SBC_INTERNAL_LEFT | SBC_INTERNAL_RIGHT | SBC_EXTERNAL_LEFT | SBC_EXTERNAL_RIGHT
            )
        bus.close()
    except Exception as error:
        print(error)
        status = -1
    return status


def actuator_feedback():
    """
    Method to actuator feedback
    Returns: 0/1 if successful, -1 if unsuccessful
    """
    return get_mcp_pin(ACTUATOR_FDBCK, BUS5, U16_ADDR)