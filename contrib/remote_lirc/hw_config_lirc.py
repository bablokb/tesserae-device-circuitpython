# ----------------------------------------------------------------------------
# hw_config_lirc.py: Configuration for LIRC support.
#
# Note that LIRC support is only available for Pi appliances.
#
# This file only provides a snippet to add to your hardware-configuration.
#
# Website: https://github.com/bablokb/tesserae-device-circuitpython
# ----------------------------------------------------------------------------

# This is not a complete hw_config! Add this snippet to your settings.py!

from local import keypad_lirc

# --- factory method for the keypad   ----------------------------------------

def _get_keypad(hal):
  """ return configured keypad. """
  if hal.BUTTONS and hal._display:
    return keypad_lirc.LIRCKeys(hal.BUTTONS[0], log=hal.log)
  return None

# --- adapt hardware configuration   -----------------------------------------

hw_config.get_keypad = _get_keypad
hw_config.BUTTONS = (
  ['KEY_0', 'KEY_1', 'KEY_LEFT', 'KEY_RIGHT',], True, True
  )
hw_config.button_names = ["0", "1", "left", "right",]

# map application names to buttons (optional)
app_config.button_names = ["zero", "one", "left", "right",]
