# ----------------------------------------------------------------------------
# hw_config_apds9960.py: Configuration for an APDS9960 gesture sensor.
#
# This file only provides a snippet to add to your hardware-configuration.
#
# Website: https://github.com/bablokb/tesserae-device-circuitpython
# ----------------------------------------------------------------------------

# This is not a complete hw_config! Add this snippet to your settings.py!

from local import keypad_apds9960

# --- create the sensor singleton from given hal   ---------------------------

def _init(hal):
  # If the board module neither defines SDA/SCL, nor I2C(), define SDA/SCL
  # here, e.g.:
  # hal.SDA = board.GP2
  # hal.SCL = board.GP3

  # As an equal alternative, define SDA/SCL as attributes of hw_config:
  # hw_config.SDA=board.GP2
  # hw_config.SCL=board.GP3

  # create the APDS9960-singleton
  keypad_apds9960.APDS(hal)

# --- Override for key-event method   ----------------------------------------

def _get_key_event(ignore_released=True):
  """ return key-event index """
  apds = keypad_apds9960.APDS()               # returns the singleton
  ev = apds.get_event()                       # returns id(==index+1), name
  if ev:
    return (ev[0]-1, ev)
  else:
    return None

# --- adapt hardware configuration   -----------------------------------------

hw_config.init = _init
hw_config.get_key_event = _get_key_event
hw_config.button_names = keypad_apds9960.EVENT_NAMES[1:]

# map application names to buttons (optional)
app_config.button_names = ["up", "down", "left", "right",]
