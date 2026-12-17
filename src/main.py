# ----------------------------------------------------------------------------
# Generic Tesserae Client.
#
# This client uses the REST-API to communicate with a Tesserae server.
# See https://github.com/dmellok/tesserae to learn about Tesserae.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/tesserae-devive-circuitpython
# ----------------------------------------------------------------------------

FIRMWARE_VERSION= "0.18.1"

# --- imports   --------------------------------------------------------------

import board
import time
import atexit
import gc
import os

import status
from settings import app_config
from base_app.ui_application import UIApplication
from tesserae_dataprovider import DataProvider
from tesserae_uiprovider import UIProvider

# --- wait for connected console   -------------------------------------------

def wait_for_console(duration=5):
  """ wait for serial connection.
  If there is no supervisor, we are on CPython and don't have to wait.
  """
  import board
  try:
    import supervisor
    import time
    elapsed = time.monotonic() + duration
    while (not supervisor.runtime.usb_connected and
           time.monotonic() < elapsed):
      time.sleep(1)
  except:
    pass

# --- cleanup at exit   ------------------------------------------------------

def at_exit(app):
  app.at_exit()

# --- application class with overrides   --------------------------------------

LOG_SRC = "App"
class App(UIApplication):
  """ class App """
  def __init__(self,*args,**kwargs):
    super().__init__(*args, ** kwargs)

    if not hasattr(self.hal, "gamut"):
      raise ValueError("'gamut' not defined in hw_config")
    if not hasattr(self.hal, "eink"):
      raise ValueError("'eink' not defined in hw_config")

    # create keypad early to catch button events
    # returns just a reference, we don't need it here
    if hasattr(self.hal, "BUTTONS"):
      self.hal.keypad()

    self.token = None
    self._etag  = None
    self._btn_event_id = 0

    # fill in attributes needed by data and ui-provider
    self.data.update({
      "fw_version":   FIRMWARE_VERSION,
      "status":       status.INITIAL,
      "url":          app_config.url,
      "name":         getattr(app_config,"name", board.board_id),
      "device_id":    getattr(app_config,"device_id", self._get_id()),
      "pairing_code": getattr(app_config,"pairing_code", None),
      "mac":          getattr(app_config,"mac", self.wifi.mac_address),
      "dl_mode":      self._get_dl_mode(),
      "dl_dir":       self._get_dl_dir(),
      "btn_event":    self._get_wake_button(),
      })

    # width, height, rotation, ...
    self._set_display_attr()

    if self.data["dl_mode"] != "FSCACHE":
      self.data["dashboard"] = self._alloc_bitmap()

    # This is POR, so read data ...
    self._read_nvram()
    # ... and force updates for normal displays or in case no etag exists
    self.data.update({
      "token":        self.token,
      "etag":         self._etag,
      "304update":    not self.hal.eink or not self._etag
      })

    # add an optional startup delay (e.g. to catch button-events)
    delay_end = time.monotonic() + getattr(app_config, "start_delay", 0)
    blink_time = getattr(self,"led_blink_init",0.1)
    while time.monotonic() < delay_end:
      self.blink(blink_time)
      self.hal.sleep(blink_time)

  # --- process button events   ----------------------------------------------

  def process_event(self, index):
    """ process button-event with given button index. """

    # no event-id for on/off configurations
    if getattr(app_config,"always_on",False):
      event_id = self._btn_event_id
      self._btn_event_id += 1
    else:
      event_id = None

    # record event in the data-model if a mapping exists
    try:
      btn_names = getattr(app_config, "button_names",
                          getattr(self.hal, "button_names", []))
      self.log(LOG_SRC, f"button names: {btn_names}")
      self.log(LOG_SRC, f"button-event (name,id): {btn_names[index]}, {event_id}")
      self.data["btn_event"] = btn_names[index], event_id
      return True
    except:
      self.log(LOG_SRC, f"warning: no application mapping for button {index}")
      return False

  # --- run at start of run()   ----------------------------------------------

  def run_start(self):
    """ process pending button event.
    This allows the user to wake with one button and press a second
    button to workaround a limited number of wake-buttons. It also
    allows to press a button during e.g. update and trigger a follow-up
    action at once.
    """
    self.process_events()

  # --- override idle-processing   -------------------------------------------

  def run_idle(self):
    """ Overriden to honor sleep_time set by data-provider """
    if self.token and not getattr(app_config, "always_on", False):
      # token acquired during the initial loop: return to the
      # main loop, which will shutdown/deep-sleep
      return
    if "sleep_time" in self.data:
      interval = self.data["sleep_time"]
    else:
      # application default run-interval
      interval = getattr(app_config, "run_interval", 60)

    self.log(LOG_SRC, f"running idle for {interval}s")
    while time.monotonic()-self._run_start < interval:
      if self.process_events():
        return
      self.hal.sleep(0.05)

  # --- run at end of run()   ------------------------------------------------

  def run_end(self):
    """ Hook to execute at end of run(): save token """

    # promote a staged etag: we only get here if update_display() returned,
    # so the frame this etag refers to has actually been painted.
    if self.data.get("etag_pending", None):
      self.data["etag"] = self.data.pop("etag_pending")

    # update data in NVRAM and attributes in self
    self._write_nvram()

    # cancel forced-update flag in case we are running in a loop
    if self.token and self._etag:
      self.data["304update"] = False

    # set local time from server time
    s_time = self.data.get("server_time", None)
    if s_time:
      self.log(LOG_SRC, f"updating RTCs")
      self.hal.update_rtc(s_time)
      now = time.localtime()
      self.log(LOG_SRC, "now:", now)

    # clear FSCACHE
    if self.data["dl_mode"] == "FSCACHE":
      for f in os.listdir(self.data['dl_dir']):
        if f.startswith("dashboard"):
          dl_file = f"{self.data['dl_dir']}/{f}"
          self.log(LOG_SRC, f"deleting {dl_file}")
          os.remove(dl_file)
          break
      os.sync()

  # --- read persisted data   ------------------------------------------------

  def _read_nvram(self):
    """ get token and etag from NVRAM """

    if hasattr(app_config,"token"):
      # use hard coded token
      self.log(LOG_SRC, f"using hard-coded token: {app_config.token}")
      self.token = app_config.token
      self.data["status"] = status.REGISTERED
    else:
      self.token = None

    self._magic = getattr(app_config, "magic", 0x4201)
    self.log(LOG_SRC, f"reading data from NVRAM with magic: {self._magic}")
    buffer = self.hal.nvram_read(0, 3)
    if not self._magic == int(buffer[:2].hex(),16):
      # magic number does not match, invalidate token
      self.log(LOG_SRC, "magic number does not match, no data read")
      self._etag = None
      self.data["status"] = status.INITIAL
      return

    # read token with given length
    if not self.token:
      # read token
      self.token = self.hal.nvram_read(3, buffer[2]).decode()
      self.log(LOG_SRC, f"token read from NVRAM: {self.token}")
      self.data["status"] = status.REGISTERED
    offset = 3 + buffer[2]
    len_etag = self.hal.nvram_read(offset, 1)[0]
    self.log(LOG_SRC, f"{len_etag=}")
    if len_etag:
      try:
        self._etag = self.hal.nvram_read(offset+1, len_etag).decode()
        self.log(LOG_SRC, f"etag read from NVRAM: {self._etag}")
      except:
        self._etag = None
        self.log(LOG_SRC, "no valid etag in NVRAM")
    else:
      self._etag = None
      self.log(LOG_SRC, "no saved etag in NVRAM")

  # --- persist token and etag   ---------------------------------------------

  def _write_nvram(self):
    """ save token and etag

    The data is saved in NVRAM as:
      magic-number,length,token,length,etag
    The magic-number allows to verify that we don't read  random garbage
    and it allows to invalidate an old token.
    """

    if (self.data["token"] == self.token and
        self.data["etag"] == self._etag):
      # no new data, nothing to save
      self.log(LOG_SRC, "not saving data (no change)")
      return
    elif self.data["token"] == None:
      # dataprovider invalidated the token, clear magic-number
      self.log(LOG_SRC, f"token invalidated, clearing NVRAM")
      self.hal.nvram_write(0, b'\x00\x00')
      return

    # write data to NVRAM
    self.token = self.data["token"]
    self._etag  = self.data["etag"]
    token = bytes(self.data["token"],'utf-8')
    if self._etag:
      etag = bytes(self.data["etag"],'utf-8')
    else:
      etag = ""
    buffer = bytearray(4 + len(token) + len(etag))
    offset = 0
    buffer[offset:2] = self._magic.to_bytes(2,'big'); offset += 2
    buffer[offset]  = len(token); offset += 1
    buffer[offset:offset+len(token)] = token; offset += len(token)
    buffer[offset]  = len(etag); offset += 1
    if len(etag):
      buffer[offset:offset+len(etag)] = etag
    self.log(LOG_SRC, f"saving '{buffer}' to NVRAM")
    self.hal.nvram_write(0, buffer)

  # --- set display attributes depending on download-mode and rotation   -----

  def _set_display_attr(self):
    """ set display attributes """

    # set display.rotation=0 to optimize OnDiskBitmap performance
    rotation = getattr(app_config,"rotation", 0)
    board_rotation = self.display.rotation
    if board_rotation in [90, 270] and self.data["dl_mode"] == "FSCACHE":
      rotation = (board_rotation + rotation) % 360

    # change format to BMP for FSCACHE
    format = ("bmp" if self.data["dl_mode"] == "FSCACHE"
              else getattr(app_config,"format", "bmp"))
    # set the display attributes
    self.data.update({
      "width":          self.display.width,
      "height":         self.display.height,
      "rotation":       rotation,
      "board_rotation": board_rotation,   # the original rotation
      "format":         format,
      "gamut":          self.hal.gamut,
      "eink":           self.hal.eink,
      })

  # --- allocate a bitmap for the display   ----------------------------------

  def _alloc_bitmap(self):
    """ pre allocate a suitable bitmap """

    from displayio import Bitmap
    col_map = {
      "mono":  2,
      "gray_4": 4,
      "bwr_3":  4,
      "bwy_3":  4,
      "spectra_6":  6,
      "acep_7colour":  7,
      "rgb16": 65535,
      "rgb24": 65535,
      }
    self.log(LOG_SRC,
      "creating Bitmap for display with " +
      f"{self.display.width}x{self.display.height}@{col_map[self.hal.gamut]}")
    gc.collect()
    if hasattr(gc,"mem_free"):
      self.log(LOG_SRC, f"free memory before Bitmap allocation: {gc.mem_free()}")
    bitmap = (Bitmap(self.display.width,
                     self.display.height,
                     col_map[self.hal.gamut]),
              None)
    if hasattr(gc,"mem_free"):
      self.log(LOG_SRC, f"free memory after Bitmap allocation: {gc.mem_free()}")
    return bitmap

  # --- helper for _sanitize   -----------------------------------------------

  def _is_noise(self, tok):
    """ check if token of board_id is noise """

    # memory-config tokens: 4mbflash, 2mbpsram, nopsram, 16mb, n8r8, ...
    if tok == "nopsram":
      return True
    if tok[0].isdigit():
      # CircuitPython does not allow a tuple in str.endswith()
      for suffix in ("mbflash", "mbpsram", "mb"):
        if tok.endswith(suffix):
          return True
    if (len(tok) >= 4 and tok[0] == "n" and "r" in tok
        and tok[1:].replace("r", "").isdigit()):
      return True
    return False

  # --- sanitize board_id   --------------------------------------------------

  def _sanitize(self, limit=25):
    """ cleanup board_id to match spec for device_id """

    VENDORS = {
      "adafruit": "af", "espressif": "esp", "waveshare": "ws",
      "pimoroni": "pim", "sparkfun": "sfe", "unexpectedmaker": "um",
    }

    s = "".join(
      c if c.isalpha() or c.isdigit() or c in "_-" else "_"
      for c in board.board_id.lower())
    toks = [t for t in s.split("_") if t and not self._is_noise(t)]
    if toks and toks[0] in VENDORS:
      toks[0] = VENDORS[toks[0]]
    s = "_".join(toks)
    if not s or not s[0].isalpha():
      s = "b" + s
    return s[:limit].rstrip("_-")

  # --- auto-generate device_id   --------------------------------------------

  def _get_id(self):
    """ auto-generate device_id """

    mac = (getattr(app_config,"mac",
                   self.wifi.mac_address)[-8:].replace(':',''))
    if self.is_pygame:
      disp_name = os.getenv("TESSERAE_DISPLAY")
      # parse name (if complete config is provided from the environment)
      disp_name = disp_name.split(',')[0].replace('.','')
      # put hostname in device_id and name
      hostname = os.uname()[1].split(".")[0]   # macOS reports "host.local"
      return f"{hostname}_{disp_name}"[:25]+f"_{mac}"
    else:
      return f"{self._sanitize()}_{mac}"

  # --- query download mode   ------------------------------------------------

  def _get_dl_mode(self):
    """ query/set download mode """

    dl_mode = getattr(app_config, "dl_mode", "AUTO")
    # sanitize illegal download modes
    if dl_mode == "PYGAME" and not self.is_pygame:
      dl_mode = "AUTO"
    elif (dl_mode == "STREAM" and
          not getattr(app_config,"format", "bmp") == "bmp"):
      dl_mode = "AUTO"

    # set download mode. TODO: check memory and also use RAM for bmp
    if dl_mode == "AUTO":
      if self.is_pygame:
        dl_mode = "PYGAME"
      elif getattr(app_config,"format", "bmp") == "bmp":
        dl_mode = "STREAM"
      else:
        dl_mode = "RAM"

    self.log(LOG_SRC, f"using dl_mode: {dl_mode}")
    return dl_mode

  # --- query download directory   -------------------------------------------

  def _get_dl_dir(self):
    """ query/set download directory """

    if getattr(app_config, "dl_mode", None) != "FSCACHE":
      return None
    if self.is_pygame:
      dl_dir = getattr(app_config, "dl_dir", self.hal.get_appdir())
    else:
      dl_dir = getattr(app_config, "dl_dir", "/")

    # check if directory exists
    try:
      os.listdir(dl_dir)
      self.log(LOG_SRC, f"using dl_dir: {dl_dir}")
      return dl_dir
    except OSError:
      raise ValueError(
        f"error: Invalid dl_dir configuration. {dl_dir} does not exist")

  # --- query wake button   ----------------------------------------------------

  def _get_wake_button(self):
    """ query wake button and return button/event_id """

    # check for button wakeup.
    self.log(LOG_SRC, "checking for button-wakeup")
    index = self.hal.get_wake_button()
    if not index is None:
      # get button-names with three levels of fallback and map button
      try:
        btn_names = []
        for obj, attr in [(app_config, "w_button_names"),
                          (app_config, "button_names"),
                          (self.hal,   "w_button_names"),
                          (self.hal,   "button_names"),]:
          if hasattr(obj, attr):
            btn_names = getattr(obj, attr)
            self.log(LOG_SRC, f"button names: {btn_names}")
            break
        button_name = btn_names[index]
      except:
        # no valid mapping
        button_name = None
    else:
      # no button wakeup, use default "button" if configured
      button_name = getattr(app_config, "def_w_button", None)
      if button_name:
        self.log(LOG_SRC, f"using default wakeup 'button': {button_name}")

    # if we don't have a button-name, return
    if not button_name:
      self.log(LOG_SRC, "no button wakeup")
      return None, None

    # no event-id for on/off configurations
    if getattr(app_config,"always_on",False):
      event_id = self._btn_event_id
      self._btn_event_id += 1
    else:
      event_id = None

    # return button and event_id
    self.log(LOG_SRC, f"wake button: (name={button_name},id={event_id})")
    return button_name, event_id

# --- main program   ---------------------------------------------------------

if hasattr(gc,"mem_free"):
  mem_free_start = f"{int(gc.mem_free()/1024)}k"
else:
  mem_free_start = "unknown"

debug = getattr(app_config,"debug",False)
if debug:
  wait_for_console()

start = time.monotonic()

data_provider = DataProvider()
ui_provider = UIProvider()
app = App(data_provider,ui_provider)
if debug:
  data_provider.log = app.log
  ui_provider.log = app.log

atexit.register(at_exit,app)
app.log("main", f"startup duration: {time.monotonic()-start:f}s")
app.log("main", f"startup free-mem: {mem_free_start}")

# initial discovery and registration
while not app.token:
  # stay online and loop until we have a valid token
  # this loops twice for /discover and once for /register
  app.run()

# main application loop
# Note: this will degenerate to a single run if 'always_on' is
#       False and there are no pending button-events, since
#       app.run() will then call shutdown/deep-sleep
once = not getattr(app_config,"always_on",False)
app.log("main", f"running {'once' if once else 'endless'}")
while True:
  app.run(once=once)
