# ----------------------------------------------------------------------------
# keypad_apds9960.py: Generate events from an APDS9960 gesture sensor.
#
# The class APDS is a singleton that wraps the sensor.
#
# Website: https://github.com/bablokb/tesserae-device-circuitpython
# ----------------------------------------------------------------------------

import atexit
from adafruit_apds9960.apds9960 import APDS9960

GAIN = 3  # 8x (i.e. max)
EVENT_NAMES = [None, 'UP', 'DOWN', 'LEFT', 'RIGHT',]

LOG_SRC = "APDS"
class APDS:
  """ APDS sensor wrapper class """

  _sensor = None
  """ the singleton instance """

  # --- object factory   -----------------------------------------------------

  def __new__(cls, hal=None):
    if APDS._sensor:
      return APDS._sensor
    return super(APDS,cls).__new__(cls)

  # --- constructor   --------------------------------------------------------

  def __init__(self, hal=None) -> None:
    """ Constructor. The first call is with a valid hal-object. """
    if APDS._sensor:
      return
    self.log = hal.log

    if getattr(hal, "SDA") and getattr(hal, "SCL"):
      # use SDA/SCL, allows override of default I2C()
      import busio
      i2c = busio.I2C(hal.SCL, hal.SDA)
      atexit.register(self._at_exit, i2c)
    elif getattr(hal, "I2C"):
      i2c = hal.I2C()
    self._apds = APDS9960(i2c)
    self._apds.proximity_gain = GAIN
    self._apds.enable_proximity = True
    self._apds.gesture_gain   = GAIN
    self._apds.enable_gesture = True

    APDS._sensor = self
    self.log(LOG_SRC,"created APDS9960")

  # --- exit processing   ----------------------------------------------------

  def _at_exit(self, i2c):
    """ release i2c """
    try:
      self.log(LOG_SRC, "releasing I2C")
      i2c.deinit()
    except:
      pass

  # --- return gesture event   -----------------------------------------------

  def get_event(self):
    """ return event as (gesture-id,gesture-name) """
    id = self._apds.gesture()
    if not id:
      return None

    self.log(LOG_SRC, f"get_event: id: {id}")
    try:
      return (id, EVENT_NAMES[id])
    except:
      return (None, None)
