Generic Tesserae Device Firmware
================================

**WORK IN PROGRESS, see [Status](#status "Status") below**


Overview
--------

This repository implements a
[Tesserae](https://github.com/dmellok/tesserae) client using
CircuitPython. Tesserae is a dashboard server, the role of the client
is to poll for an updated dashboard and display it on a display. For
alternative (native) clients and to learn about the full power of
Tesserae, visit the Tesserae repository or the [Tesserae
dokumentation](https://docs.tesserae.ink/).

CircuitPython runs on as of today 655 boards. It also runs on a normal
laptop/PC using Blinka. So the rationale of this project is to provide
a generic client that runs on all boards that support CircuitPython and
are powerful enough to drive a display.

This repository uses at it's core the [CircuitPython Base
App](https://github.com/bablokb/circuitpython-base-app) that provides
the logic to pull data, update a display and go to sleep (or shutdown)
afterwards.

While CircuitPython already provides a stable API across architectures
and boards, two additional levels of abstraction are necessary. A
*hardware abstraction layer* (HAL) and a *configuration layer*. The
HAL will deal with builtin board-specific peripherals (e.g. buttons,
low-power electronics), while the configuration layer allows a given
board to run with different peripherals (e.g. displays or buttons).

The core take away is: this client will not automagically run on any
device. But to make it run, it is only necessary to create a suitable
configuration and maybe to create the necessary HAL.


Status
------

This list is not a priority list.

  - [ ] Automated setup of PiOS based clients (using cloud-init)
  - [ ] Support touch displays
  - [ ] Add example configurations for more hardware devices
  - [X] Support the APDS9960 gesture sensor
  - [X] Support LiRC (infrared remote control) for Pi appliances
  - [X] Support CEC for Pi appliances connected to a TV set
  - [X] Support buttons
  - [X] Show messages during registration
  - [X] Support memory constrained systems by caching files on SD
  - [X] Support PNG for systems with enough memory
  - [X] Improve documentation
  - [X] Client side scheduled wakeup and polling
  - [X] Support "on/off" or "on/deep-sleep" workflows for devices
        running on batteries
  - [X] Honor ETAG / 304 on e-ink displays
  - [X] Memory optimized download of dashboards 
  - [X] Application configuration
  - [X] Emulation of arbitrary displays using PyGame-Displayio
  - [X] Basic workflow for "always-on" devices is functional


Hardware Requirements
---------------------

CircuitPython itself uses a fair amount of RAM. This limits the
available memory for the operation of a client. The client mainly
needs memory for the network stack and the bitmap that is drawn on the
display.

ESP32S2/ESP32S3 base systems with PSRAM are usually a better choice
than other systems. E.g. the Inky-Frame 5.7 has a display with 600x448
pixels and is driven by an embedded Pico-W. This combination cannot
download the dashboard and update the display in one go. The second
generation Inky-Frame 7.3 with a Pico2-W in contrast does work.

Memory constrained systems need to download the dashboard to a
filesystem cache before updating the display. Currently, an external
SD card is the only recommended option.

Another aspect is support for deep-sleep. While the Inky-Frames
support very low power states due to special hardware, other
RP2xxx-devices use much more energy compared to ESP32xx systems. For
RP2350 systems, mainline CircuitPython adds deep-sleep support
starting with the upcoming version 10.4.0.


Tested Devices
--------------

Successfully tested:

  - **[SB-Components Enk-Pi](https://shop.sb-components.co.uk/products/enkpi)**
  - **Waveshare Pico-ResTouch-LCD-3.5" (480x320) with
    Pimoroni Pico Plus 2 W**. The display is special, it needs a hacked
    version of CircuitPython. It should also work with the Pico-W but then it
    needs caching on the integrated SD
  - **Waveshare Pico-ResTouch-LCD-2.8" (320x240) with Pico-W**: works with caching on SD
  - **Pico-W with Adafruit legacy 1.54" tri-color e-ink (152x152)**
  - **Pico-W with SharpMemory-Display (420x200)**
  - **Inky-Impression 7.3** (Spectra6) with Pico2-W (with adapter)
  - **Adafruit MagTag**
  - **Blinka with PyGame-Displayio** on Linux, Pi3, Pi5
  - **Blinka with PyGame-Displayio** on MacOS
  - **Pimoroni Inky-Frame-5.7** (ACeP, embedded Pico-W): works with caching on SD
  - **Pimoroni Inky-Frame-7.3** (ACeP, embedded Pico-W): works with caching on SD
  - **Pimoroni Badger2350** (RP2350, 264x176, 4 graylevels)

Failed devices:

  - currently none reported


Installation
------------

This repository uses submodules, so you either need to clone with

    git clone --recurse-submodules https://github.com/bablokb/tesserae-device-circuitpython

or update the submodules after a normal clone:

    git clone https://github.com/bablokb/tesserae-device-circuitpython
    git submodule update --init --recursive

See [PC/Laptop Installation](./docs/pc-install.md) for how to install this
client on a Linux-PC, and [Pi Installation](./docs/pi-install.md) for the
installation on a Raspberry Pi.

[macOS Installation](./docs/mac-install.md) documents the Mac specific
steps. No macOS-specific HAL is needed: forcing Blinka to identify as
a generic Linux-PC lets the existing `GENERIC_LINUX_PC` HAL be reused
unchanged.

Read [CircuitPython Device Installation](./docs/mcu-install.md) for
how to install this client on a MCU.


Configuration
-------------

The central configuration file is `src/settings.py` which is not
tracked by the repository. Copy the blueprint `src/settings_template.py`
to `src/settings.py` and edit where appropriate.

Read the [configuration guide](./docs/configuration.md) for all the details.

See `contrib/` for real life hardware configuration examples.


Contributing
------------

PRs, e.g. configuration layer examples, are welcome.
