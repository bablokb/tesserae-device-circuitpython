Gesture Sensor Support
======================

The files in this directory implement support for an APDS9960 gesture
sensor. Others sensors work similar and need only minimal code changes.


Prerequisites
-------------

Install the necessary driver library `adafruit_circuitpython_apds9960`.


Configuration
-------------

Copy `contrib/gesture_apds9960/keypad_apds9960.py` to `src/local`.
Paste the contents of `contrib/gesture_apds9960/hw_config_apds9960.py`
to your `settings.py` and adapt to your needs (key-mappings).
