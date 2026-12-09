# ----------------------------------------------------------------------------
# keypad_lirc: a keypad-module compatible class that captures Ir-events.
#
# Website: https://github.com/bablokb/tesserae-device-circuitpython
# ----------------------------------------------------------------------------

import keypad
import time
import os
import socket
import select

LOG_SRC = "LIRC"
class LIRCKeys(keypad._KeysBase):
  # pylint: disable=too-many-instance-attributes
  """Capture IR remote key presses and create events"""

  # constants   ------------------------------------------------------------

  POLL_INTERVAL  = 15
  LIRC_SOCKET = "/var/run/lirc/lircd"

  # --- constructor   --------------------------------------------------------

  def __init__(self, keys, *, value_when_pressed = None,
               pull=True, interval=0, max_events=64, log=None):
    """ constructor """
    if log:
      self.log = log
    self._scanning = True
    self._interval = interval
    self._keycodes = keys
    self._value_when_pressed = value_when_pressed
    self._last_scan = time.monotonic()
    self._currently_pressed = [False] * self.key_count
    self._previously_pressed = [False] * self.key_count


    super().__init__(interval, max_events, self._keypad_keys_scan)

  # --- print debug-message   ------------------------------------------------

  def log(self, src, *args):
    """ print (debug) message. Override from application """
    pass

  # --- deinit and close adapter   -------------------------------------------

  def deinit(self):
    """Stop scanning"""
    self._scanning = False
    super().deinit()

  # --- reset internal state   -----------------------------------------------

  def reset(self):
    """Reset the internal state of the scanner"""

  # --- return number of keys that are scanned   -----------------------------

  @property
  def key_count(self):
    """The number of keys that are being scanned. (read-only)"""
    return len(self._keycodes)

  # --- scanning loop   ------------------------------------------------------

  def _scanning_loop(self):
    """This is called in a thread.
    """
    self.log(LOG_SRC, f"_scanning_loop(): ")

    # wait for socket
    socket_wait = 0.5
    while not os.path.exists(LIRCKeys.LIRC_SOCKET):
      if socket_wait < LIRCKeys.POLL_INTERVAL/2:
        socket_wait *= 2
        self.log(LOG_SRC, f"_scanning_loop(): waiting for socket")
      if not self._scanning:
        self.log(LOG_SRC, f"_scanning_loop(): terminated early")
        return

    # make sure the open call does not block
    lirc_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    lirc_socket.connect(LIRCKeys.LIRC_SOCKET)
    p_fd = lirc_socket.fileno()
    
    lirc_file = lirc_socket.makefile('r')
    poll_obj = select.poll()
    poll_obj.register(p_fd,select.POLLPRI|select.POLLIN)

    while True:
      self.log(LOG_SRC, f"_scanning_loop(): polling {LIRCKeys.LIRC_SOCKET}")
      poll_result = poll_obj.poll(LIRCKeys.POLL_INTERVAL*1000)
      for (fd,event) in poll_result:
        self.log(LOG_SRC, f"_scanning_loop(): processing poll-event: {event}")

        # do some sanity checks
        if event & select.POLLHUP == select.POLLHUP:
          self.log(LOG_SRC, f"_scanning_loop(): PULLHUP received")
          # we just wait and hope the LIRC comes back
          start = time.monotonic()
          while time.monotonic()-start < LIRCKeys.POLL_INTERVAL:
            if not self._scanning:
              break
            time.sleep(0.05)
          if not self._scanning:
            break   # for-loop
          continue

        line = lirc_file.readline()
        self._check_key(line)
      if not self._scanning:
        break   # top-level while

    poll_obj.unregister(lirc_socket)
    lirc_file.close()
    lirc_socket.close()
    self.log(LOG_SRC, f"_scanning_loop(): terminated")

  # --- scan keys from scanning-loop (never called)   ------------------------

  def _keypad_keys_scan(self):
    """Never called, since we override _scanning_loop"""

  # --- check for valid key and create event   -------------------------------

  def _check_key(self, lirc_event):
    """Parse the lirc-event and check the given event for a key
    in our list. This method is called from the background LIRC thread"""

    self.log(LOG_SRC, f"_check_key(): raw LIRC-event: {lirc_event}")

    [_hex,rep_count,key,_irname] = lirc_event.split(" ")
    rep_count = int(rep_count,16)
    if rep_count:
      # ignore repeated keys
      self.log(LOG_SRC, f"_check_key(): ignoring repeat with count: {rep_count}")
      return

    elapsed = time.monotonic() - self._last_scan
    if self._interval - elapsed > 0:
      # simulate _scanning_loop: every self._interval
      return
    self._last_scan = time.monotonic()
    # check keys (record all keys if list of keys is empty)
    keys = (
        enumerate(self._keycodes)
        if self._keycodes
        else [(key, key)]
    )
    for key_number, keycode in keys:
      if key == keycode:
        self._events.keypad_eventqueue_record(key_number, True)
        return
    self.log(LOG_SRC, f"_check_key(): ignoring {key=}")
    return
