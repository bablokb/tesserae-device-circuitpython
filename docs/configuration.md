Configuration
=============

Overview
--------

The configuration file is the Python file `src/settings.py`. This file
must create three objects of type `Settings`:

    class Settings:
      pass

    secrets = Settings()     # WLAN credentials (only needed for real hardware)
    app_config = Settings()  # application configuration
    hw_config = Settings()   # hardware configuration

These objects will be imported by other parts of the application.


Reference
---------

The detailed reference for `secrets` and `hw_config`, is in the [base
app
documentation](https://github.com/bablokb/circuitpython-base-app/config-reference-md).

The reference for application specific configuration is
[here](./docs/app_config.md).

The next sections give some typical examples. These should serve as a
blueprint for your own configuration.

For devboards with builtin hardware, it makes more sense to create a
hardware abstraction layer file (HAL) instead of using settings from
`hw_config`. HALs are distributed with the
[base-application](https://github.com/bablokb/circuitpython-base-app)
and can be reused across different applications.

Otherwise, `hw_config` needs at least three attributes:

  - `gamut`
  - `eink`
  - `get_display`

See the examples below and the files in the [contrib
directory](../contrib/Readme.md).


Examples
========

  - [Minimal Example](#minimal-example)
  - [Template Example](#template-example)
  - [External Display](#mcu-with-an-external-busdisplay)
  - [Buttons](#buttons)
  - [CEC](#cec)
  - [LiRC](#lirc)
  - [Gesture Sensor](#gesture-sensor)
  - [Low Memory Systems (SD caching)](#low-memory-systems)


Minimal Example
---------------

This is a minimal example, that will work with a board with integrated
display (i.e. the `board`-module has a `board.DISPLAY`-attribute:

    class Settings:
      pass

    # credentials
    secrets = Settings()
    secrets.ssid      = 'my-ssid'
    secrets.password  = 'my-secret-password'

    # application configuration
    app_config = Settings()
    app_config.url = "http://tesserae.local:8765/
    app_config.app_name = "Tesserae-Client-1"    # for Blinka/PyGame

    # hardware configuration
    hw_config = Settings()
    hw_config.gamut = "mono" # rgb16, rgb24, acep_7colour, spectra_6, gray_4
    hw_config.eink  = True   # True|False


Template Example
----------------

The file `src/settings_template.py` is a bit more detailed. It creates
all three configuration objects.

If you drop a `my_hardware.py` into `src/local`, it will import
`hw_config` from this file. Otherwise, it will fall back to the
minimal `hw_config`-object from the previous example.

The exception is an environment based on Blinka/PyGame: here it
will create `hw_config` and `app_config`-settings that are suitable
for that runtime.


MCU With an External BusDisplay
-------------------------------

A generic MCU does not have a builtin display and therefore the
`board`-module does not have a `DISPLAY` attribute. To use such a
combination, use the hardware configuration below.

The example is for an ST7789 display, but it will work with minimal
changes for other displays with similar drivers as well.

See [`../contrib/hw_config_st7789.py`](../contrib/hw_config_st7789.py)
for the full code and
[`../contrib/hw_config_sharp400.py`](../contrib/hw_config_sharp400.py)
for a variant for the Adafruit Sharp-Display.

    import atexit
    import busio
    import displayio
    import fourwire
    from adafruit_st7789 import ST7789

    # --- basic display configuration   ----------

    WIDTH      = 320
    HEIGHT     = 240
    ROTATION   = 90
    BRIGHTNESS = 0.8
    DRIVER     = ST7789

    # --- hardware-pins   ------------------------

    SCK_PIN   = board.GP10
    MOSI_PIN  = board.GP11
    MISO_PIN  = board.GP12
    DC_PIN    = board.GP8
    RST_PIN   = board.GP15
    CS_PIN    = board.GP9
    BL_PIN    = board.GP13

    # --- atexit processing   --------------------

    def at_exit(spi):
      """ release spi """
      spi.deinit()

    # --- display-factory method   ---------------

    def _get_display(hal):
      """ create display with configured driver """

      displayio.release_displays()
      spi = busio.SPI(SCK_PIN,MOSI=MOSI_PIN,MISO=MISO_PIN)
      atexit.register(at_exit,spi)
      display_bus = fourwire.FourWire(
        spi, command=DC_PIN, chip_select=CS_PIN,
        reset=RST_PIN, baudrate=40_000_000
      )
      display = DRIVER(display_bus, width=WIDTH, height=HEIGHT,
                       rotation=ROTATION,
                       brightness=BRIGHTNESS, backlight_pin=BL_PIN,)
      return display

    # hardware configuration   -------------------

    class Settings:
      pass

    hw_config = Settings()
    hw_config.get_display  = _get_display
    hw_config.gamut = "rgb16"
    hw_config.eink  = False


Buttons
-------

To use buttons, either the HAL or `hw_config` must define (at least)
the attribute `BUTTONS`:

    # hardware configuration   -------------------

    class Settings:
      pass

    hw_config = Settings()
    hw_config.get_display  = _get_display
    hw_config.gamut = "rgb16"
    hw_config.eink  = False

    # format is ([pin, ...], value, pull)
    hw_config.BUTTONS = ([board.D15, board.D14, board.D12, board.D11],
                         False, True)
    # format is ([pin, ...], value, edge, pull)
    hw_config.WAKE_PINS = ([board.D15, board.D11],
                           False, False, True)

`WAKE_PINS` default to `BUTTONS`. Only set `WAKE_PINS` if the device
cannot (or should not) wake up on the full set of buttons.

On Blinka/PyGame, the buttons must be PyGame key constants
(e.g. `pygame.K_LEFT`).

Physical buttons must be mapped to Tesserae button names which in turn
maps these names to actions. The first mapping is done in `app_config`:

    # application configuration   ----------------

    app_config = Settings()
    app_config.url = "http://tesserae.local:8765/
    app_config.app_name = "Tesserae-Client-1"    # for Blinka/PyGame
    app_config.button_names = ["left", "up", "down", "right"]
    app_config.w_button_names = ["left", "right"]

The second mapping is done on the server
(Settings->Devices->Device->Controls).

On POR or a timed wakeup from deep-sleep, no button information is
passed to the server. To change this behavior, set `app_config.def_w_button`, e.g.

    app_config.def_w_button = "refresh"

will force a refresh of the default dashboard on every POR/wakeup.

If the HAL or hw_config defines default button names, they are used as
fallback values if the application does not define the mapping itself.

Buttons that are *not* mapped by the application are delegated to the
HAL/hw_config, if the method `hal.process_event(app, index)` exists.


CEC
---

Pi appliances attached to a TV set can use the remote control of the TV as a
keypad. The only difference to normal button-support is a special
factory method for the CEC-keypad.

Installation instructions are in
[../contrib/remote_cec/Readme.md](../contrib/remote_cec/Readme.md).


LiRC
----

Pi appliances can use an infrared remote-control as a keypad. The only
difference to normal button-support is a special factory method for
the LiRC-keypad.

Installation instructions are in
[../contrib/remote_lirc/Readme.md](../contrib/remote_lirc/Readme.md).


Gesture Sensor
--------------

Instead of using a keypad, a gesture sensor can also be used to
emulate key presses.

An example implementation for the common and cheap APDS9960 is in the
`contrib/gesture_apds9960` directory. For details, read the
[Installation instructions](../contrib/gesture_apds9960/Readme.md).


Low Memory Systems
------------------

If the MCU does not have enough memory to hold the complete bitmap of
the dashboard in memory, caching it in the filesystem is an option.
Examples in the wild are usually a Pico-W combined with a large
display, e.g. the first generation Pimoroni Inky-Frame series.

The workflow changes from *wakeup->fetch->display->sleep->reset* to
*wakeup->fetch->save->load-and-display on-the-fly->sleep->reset*. It
uses `OnDiskBitmap` for loading the image on-the-fly. This is slower
than loading the bitmap into RAM, but with a number of internal tweaks
the update time is acceptable.

Since the main filesystem of CircuitPython is normally not writable,
this typically needs an available SD-breakout for the file cache (but
see below for alternatives).

To configure the system for caching, do the following:

  1. Remove all wifi credentials (if any) from your `settings.toml`
     on the device. This will prevent that the system loads the wifi-stack.
  2. Add `CIRCUITPY_SDCARD_USB = false` to your `settings.toml`. This
     will prevent that the mounted SD card is presented to the host.
     Otherwise, the host will flood the device with USB-traffic for
     about 30 seconds.
  3. Add an `_init(hal)` method to your hardware configuration:

         def _init(hal):
            ...
         ...
         hw_config.init = _init

     Within `init()`, mount the SD-card. For boilerplate code, see the
     [IL0373 example](../contrib/hw_config_il0373.py) for a SD on a
     shared SPI bus and the
     [UC8179 example](../contrib/hw_config_uc8179_tricolor.py)
     for a SD on a dedicated SPI bus.
  4. Add the following options to your application configuration:

         app_config.dl_mode = "FSCACHE"
         app_config.dl_dir  = "/sd"


Alternatives to the SD-Cache
----------------------------

There are two alternatives to the SD-cache that use normal internal flash:
either cache to a `/saves`-partition or cache to the root filesystem `/`.

The `/saves`-partition is part of the flash and created at *compile
time*. It is usually not available in stock CircuitPython firmware. To
use a `/saves`-partition, a custom build of CircuitPython is
necessary. An advantage of this partition is that it does not need to
be mounted and it is safe to write to it. Without the option in (1)
above, it is also exposed read-only to the host.

Since the root-filesystem of the device is writable by the host, it is
normally not writable by a CircuitPython program.  Starting from CP
10.3.0, this can be changed with the following code fragment from
within `_init()` instead of mounting the SD-card:

    import storage
    storage.unsafe_disable_usb_drive()

To prevent filesystem corruption, make sure the CIRCUITPY-drive is not
mounted on the host. On Linux and macOS, deactivate automounting and
use a mount-copy-umount workflow to update program files. On Windows,
eject the CIRCUITPY-device after updating files.

**Big fat warning**: If something goes wrong, you might be left with a
system that you cannot update. Therefore **it is not recommended that
you use this feature** unless you really know what you are doing. In
case your system is bricked, you should download a "nuke"-uf2
(e.g. from
<https://github.com/Gadgetoid/pico-universal-flash-nuke/releases/tag/v1.1.0>),
"install" it on the device and then start from the beginning, i.e.
with the installation of CircuitPython.

**This feature is available, but broken in CP 10.3.0, so don't use it**.

Note that both alternatives might not work on the Pico-W, since the
free space in flash is also limited (about 200K free).
