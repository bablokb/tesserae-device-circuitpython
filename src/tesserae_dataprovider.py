# ----------------------------------------------------------------------------
# Dataprovider for the Generic Tesserae Client.
#
# This client uses the REST-API to communicate with a Tesserae server.
# See https://github.com/dmellok/tesserae to learn about Tesserae.
#
# Author: Bernhard Bablok
# License: GPL3
#
# Website: https://github.com/bablokb/tesserae-devive-circuitpython
# ----------------------------------------------------------------------------

import gc
import time

from settings import app_config
from tesserae_api import Tesserae_ID, Tesserae_API
import imageload
import status

# --- main data-provider class   ---------------------------------------------

LOG_SRC = "DataProvider"
class DataProvider:

  def __init__(self):
    self._wifi  = None
    self._api   = None

  # --- print debug-message   ------------------------------------------------

  def log(self, src, *args):
    """ print (debug) message. Override from application """
    pass

  # --- set wifi-object   ----------------------------------------------------

  def set_wifi(self,wifi):
    """ callback set wifi-object """
    self._wifi = wifi

  # --- create API interface   -----------------------------------------------

  def _create_api(self):
    """ create API interface """
    self.log(LOG_SRC, "creating API-interface")
    if not self._wifi.radio.connected:
      try:
        self._wifi.connect()
      except Exception as ex:
        self.log(LOG_SRC, f"connection failed with exception: {ex}")
        self._data["status"] = status.ERR_NET
        raise

    self._panel = Tesserae_ID(self._data["name"],
                              self._data["device_id"],
                              self._data["width"],
                              self._data["height"],
                              self._data["rotation"],
                              self._data["format"],
                              self._data["gamut"],
                              self._data["mac"])
    self._api   = Tesserae_API(self._panel.id,
                               self._data["url"],
                               self._wifi.requests,
                               token=self._data["token"])

    if getattr(app_config, "debug_api", False):
      self._api.log = self.log
    self._api.timeout(getattr(app_config, "api_timeout", 5))

  # --- create bitmap   ------------------------------------------------------

  def _create_bitmap(self, file_ext):
    """ create a bitmap, palette """

    gc.collect()
    if hasattr(gc,"mem_free"):
      self.log(LOG_SRC, f"free memory before imageload: {gc.mem_free()}")

    # reuse existing bitmap if available
    dl_mode = self._data["dl_mode"]
    if not dl_mode == "PYGAME":
      # only the (bitmap,palette)-tuple can be reused. FSCACHE stores an
      # OnDiskBitmap here, which is not subscriptable.
      dashboard = self._data.get("dashboard", None)
      bitmap = dashboard[0] if isinstance(dashboard, tuple) else None

    # download to RAM or surface if required
    if dl_mode in ["PYGAME", "RAM"]:
      import io
      start = time.monotonic()
      io_obj = self._api.url_content(io_obj=io.BytesIO(bytearray(0)))
      self.log(LOG_SRC, f"url_content(): {time.monotonic()-start:0.1f}s")

    # create PyGame surface if requested
    if dl_mode == "PYGAME":
      import pygame
      start = time.monotonic()
      self._data["dashboard"] = pygame.image.load(io_obj).convert()
      self.log(LOG_SRC, f"pygame.image.load(): {time.monotonic()-start:0.1f}s")
      io_obj.close()

    # stream the bmp to the bitmap. main.py enforces bmp for STREAM
    elif dl_mode == "STREAM":
      response = self._api.url_content(io_obj=None)
      # adafruit_requests only supports a single request at a time,
      # so process it now before we call /status. The response
      # is closed automatically.
      self._data["dashboard"] = imageload.load(
        imageload.ResponseReader(response), bitmap)

    # download to buffer first, then create the Bitmap-object
    elif dl_mode == "RAM":
      start = time.monotonic()
      self._data["dashboard"] = imageload.load(io_obj, bitmap)
      self.log(LOG_SRC, f"imageload.load(): {time.monotonic()-start:0.1f}s")
      io_obj.close()

    # download directly to a file and create an OnDiskBitmap
    elif dl_mode == "FSCACHE":
      dl_fname = f"{self._data['dl_dir']}/dashboard.{file_ext}"
      dl_file = None

      for attempt in range(Tesserae_API.RETRIES):
        try:
          dl_file = open(dl_fname,"wb")
          start = time.monotonic()
          self._api.url_content(io_obj=dl_file)
          self.log(LOG_SRC, f"url_content(): {time.monotonic()-start:0.1f}s")
          self.log(LOG_SRC, f"downloaded file to {dl_fname}")
          dl_file.flush()
          dl_file.close()
          self.log(LOG_SRC, "creating OnDiskBitmap from image file")
          import displayio
          self._data["dashboard"] = displayio.OnDiskBitmap(dl_fname)
          break
        except Exception as ex:
          self.log(LOG_SRC, f"download failed with exception: {ex}")
          if attempt == Tesserae_API.RETRIES-1:
            raise
        finally:
          try:
            if dl_file:
              dl_file.flush()
              dl_file.close()
          except:
            pass

    # illegal mode
    else:
      data.pop("sleep_time", None)
      data["status"] = status.ERR_UNKNOWN
      raise NotImplementedError(f"invalid download-mode {dl_mode}")

    gc.collect()
    if hasattr(gc,"mem_free"):
      self.log(LOG_SRC, f"free memory after imageload: {gc.mem_free()}")
    return

  # --- discovery helper   ---------------------------------------------------

  def discover(self):
    """ use discovery """
    code, headers, resp = self._api.discover()

    # bail out (fatal errors):
    if code != 200:
      self._data.pop("sleep_time", None)
      self._data["status"] = status.ERR_UNKNOWN
      raise RuntimeError(
        f"Tesserae-Server HTTP-Code: {code}, content: {resp}")
    if headers.get("x-tesserae-device-id-changed", "false") != "false":
      self._data.pop("sleep_time", None)
      self._data["status"] = status.ERR_MAC
      raise RuntimeError(
        f"error: duplicate MAC for device_id: {self._data['device_id']}")

    if resp.get("registered",False):
      self._data["status"] = status.REGISTERED
      self.log(LOG_SRC, f"registered with token: {self._api.token}")
      self._data["token"] = self._api.token
      return 0
    else:
      self._data["status"] = status.WAITING
      self.log(LOG_SRC, "waiting for admin registration")
      return resp.get("retry_after_s",30)

  # --- register helper   --------------------------------------------------

  def register(self, pairing_code):
    """ use fallback registration """
    code, headers, resp = self._api.register(pairing_code)
    if code not in [200, 201]:
      # bail out
      self._data.pop("sleep_time", None)
      self._data["status"] = status.ERR_UNKNOWN
      raise RuntimeError(f"Tesserae-Server HTTP-Code: {code}, content: {resp}")
    self._data["token"] = self._api.token
    self._data["status"] = status.NO_PUSH
    if not "configuration" in resp:
      self._data["sleep_time"] = getattr(app_config, "run_interval", 60)
    else:
      self._data["sleep_time"] = resp["configuration"].get("sleep_interval_s",60)
    self.log(LOG_SRC,
      f"registered with token: {self._api.token} (reused: {resp['reused_existing']}"
    )

  # --- query data   ---------------------------------------------------------

  def update_data(self,data):
    """ callback for App: query data and update data-object """

    # this data provider follows the discover/register workflow from the
    # docs.

    # save a reference to the model
    self._data = data
    # create and cache the API interface
    if not self._api:
      self._create_api()

    # skip discovery/registration if we have a token
    if not data["token"]:
      if data["pairing_code"]:
        self.register(data["pairing_code"])
        return
      else:
        wait_time = self.discover()
        if wait_time:
          # not yet registered by admin
          data["sleep_time"] = wait_time
          return

    # at this point we should have a token (or the pairing code is invalid)
    self._api.etag = data["etag"]
    start = time.monotonic()
    params = {}
    try:
      event = data.pop("btn_event", None)   # consume event
      if not event and hasattr(app_config, "auto_button"):
        # emulate event for auto-button.
        # N.B: at POR/wake, the event is (None, None),
        # so this code path is only valid for always-on displays
        event = [getattr(app_config, "auto_button"), None]
      if event and event[0]:
        params["button"] = event[0]
        self.log(LOG_SRC, f"/frame: using button={event[0]}")
        if not event[1] is None:
          params["button_event_id"] = event[1]
        if event[0] == "refresh":
          self._api.etag = None
      code, resp = self._api.frame(params)
    except Exception as ex:
      data.pop("sleep_time", None)
      data["status"] = status.ERR_NET
      raise
    self.log(LOG_SRC, f"/frame: {time.monotonic()-start:0.1f}s")
    self.log(LOG_SRC, f"api.frame(): HTTP-code: {code}")
    if resp:
      self.log(LOG_SRC, resp)

    if code not in [200, 204, 304, 401, 403, 404]:
      data.pop("sleep_time", None)
      data["status"] = status.ERR_UNKNOWN
      raise RuntimeError(f"/frame: unexpected HTTP return code {code}")

    # if token is invalid, delete and restart
    if code in [401, 403, 404]:
      self.log(LOG_SRC, "invalid bearer token")
      self._api.token = None
      self._api.etag = None
      data["token"] = None
      data["sleep_time"] = 1
      data["status"] = status.INITIAL

    # stage the etag. It is promoted to data["etag"] by run_end(), i.e.
    # only after the frame has actually been painted.
    if code == 200:
      self.log(LOG_SRC, f"new etag: {self._api.etag}")
      data["etag_pending"] = self._api.etag

    # fetch dashboard data for HTTP200 and if requested
    if code == 200 or (code == 304 and data["304update"]):
      # extract the file-extension in case _create_bitmap needs it
      ext = resp["url"].split('?')[0].split('.')[-1]

      # check if extension is bmp if FSCACHE is set. Otherwise,
      # force re-registration
      if self._data["dl_mode"] == "FSCACHE" and ext != "bmp":
        self.log(LOG_SRC, "FSCACHE needs bmp, not png. Forcing new registration")
        self._api.token = None
        data["token"] = None
        data["sleep_time"] = 1
        data["status"] = status.INITIAL
        return

      self.log(LOG_SRC, f"fetching dashboard for HTTP-code {code}")
      start = time.monotonic()
      response = None
      try:
        self._create_bitmap(ext)
        data["status"] = status.READY
      except Exception as ex:
        self.log(LOG_SRC, "failed to create bitmap from response")
        self.log(LOG_SRC, f"  Exception: {ex}")
        data.pop("sleep_time", None)
        data["status"] = status.ERR_UNKNOWN
        raise
      finally:
        if response:
          response = None
      self.log(LOG_SRC, f"fetch dashboard: {time.monotonic()-start:0.1f}s")
    elif code == 204:
      data["status"] = status.NO_PUSH
    elif code == 304:
      data["status"] = status.NO_UPDATE

    # cleanup and log memory state
    gc.collect()
    if hasattr(gc,"mem_free"):
      self.log(LOG_SRC, f"free memory after cleanup: {gc.mem_free()}")

    if code < 400:
      # send status (with battery information)
      start = time.monotonic()
      try:
        code, headers, resp = self._api.status(
          {"battery_mv": 1000*data["bat_level"],
           "fw_version": (f'CP client: {data["fw_version"]}/'+
                          f'CP API: {self._panel.id["fw_version"]}'),
           })
      except Exception as ex:
        self.log(LOG_SRC, f"/status: failed with exception {ex}")
        # clear sleep-time, but ignore exception on /status
        data.pop("sleep_time", None)
        return
      self.log(LOG_SRC, f"/status: {time.monotonic()-start:0.1f}s")
      self.log(LOG_SRC, f"api.status(): HTTP-code: {code}")
      if code == 200:
        self.log(LOG_SRC, resp)
        data["sleep_time"] = resp.get("next_poll_s",30)
        s_time = resp.get("server_time", None)
        s_off  = resp.get("tz_offset_seconds", None)
        if s_time and s_off:
          data["server_time"] = s_time + s_off
      else:
        # clear sleep-time, but ignore exception on /status
        data.pop("sleep_time", None)
        return
    return
