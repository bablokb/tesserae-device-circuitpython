import time
import keypad_lirc

# set to True to catch all keys
ALL_KEYS = False

# create keypad
if ALL_KEYS:
  kp_keys = []
else:
  kp_keys = ['KEY_0', 'KEY_1', 'KEY_LEFT', 'KEY_RIGHT',]

kp = keypad_lirc.LIRCKeys(kp_keys, value_when_pressed=True, interval=0.02,
                        log=print)

while True:
  event = kp.events.get()  # a keypad-event, not a pygame-event!
  if event:
    print(f"{event.key_number=}")
  time.sleep(0.2)
