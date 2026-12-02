Application Configuration
=========================

Overview
--------

All application settings are attributes of a value-holder class. A minimal
example would be:

    class Settings():
      pass
    app_config = Settings()
    app_config.url = "http://tesserae.local:8765/
    app_config.device_id = "device_nr_1"
    app_config.name = "Weather Info Kitchen"
    app_config.app_name = "Tesserae-Client-1"

The following table documents existing settings. Only a subset is
necessary, since sensible defaults exist. For details about individual
settings, see the sections below.

| Attribute      | Type    | Mand. | Def.   | Description                 |
|----------------|---------|-------|--------|-----------------------------|
| url            | str     | yes   |        | URL of Tesserae-server      |
| device_id¹     | str     | no    |        | Technical ID of device      |
| name           | str     | no    | ²      | Pretty Name of device       |
| mac            | str     | no    |        | MAC-address as hex-string   |
| format         | str     | no    | "bmp"  | dashboard image format      |
| rotation       | int     | no    | 0      | one of 0, 90, 180, 270      |
| dl_mode        | str     | no    | "AUTO" | Download mode               |
| dl_dir         | str     | no    | "/"    | Download directory          |
| token          | str     | no    |        | Token code                  | 
| pairing_code   | str     | no    |        | Pairing code                |
| magic          | int     | no    | 0x4101 | Magic number                |
| always_on      | bool    | no    | False  | Run in a loop               |
| debug          | bool    | no    | False  | Verbose app messages        |
| debug_api      | bool    | no    | False  | Verbose API operation       |
| app_name       | str     | no³   |        | Local application name      |
| retry_on_fail  | bool    | no    | False  | Retry on failures           |
| run_interval   | int     | no    | 60     | Fallback interval           | 
| time_table     | list    | no    |        | Local scheduling            |
| lang           | str     | no    |        | Language code for messages  |
| button_names   | list    | no    |        | list of button names        |
| w_button_names | list    | no    |        | list of wake button names   |
| def_w_button   | str     | no    |        | default wake button name    |
| start_delay    | int     | no    | 0      | add delay after init        |
| logger         | method  | no    |        | return log-writer           |
| api_timeout    | int     | no    | 5      | timeout for api-calls       |
| auto_button    | str     | no    |        | emulate button after idle   |

¹ Legacy only - don't use for new configurations
² The name defaults to `board.board_id`
³ Mandatory only for Blinka/PyGame based systems


url
---

The URL of the Tesserae server.


device_id
---------

This is the technical id of a device within Tesserae and is calculated
automatically from `board.board_id` and the MAC-address (on
Blinka-systems: hostname and MAC-address). Existing devices that are
already registered should keep this setting.  Otherwise, don't set
this value unless you know what you are doing.


name
----

The pretty name of a device. Defaults to `board.board_id`.


mac
---

The MAC-address is usually auto detected. If not, set it explicitly.


format
------

The binary format of dashboards images. Suported formats: `bmp` and
`png`.


rotation
--------

This setting requests content rotation on server side before delivery
to the client. Don't confuse this with the `rotation=` parameter of
CircuitPython display-classes. The latter is necessary for the low-level
driver to rotate content to match physical dimensions of the hardware.

`app_config.rotation` is necessary for

  - boards with builtin displays that are not used in the default ("natural")
    orientation, e.g. a Pimoroni Inky-Frame in portrait mode.
  - a Pi5 lite-system with a Pi-Touch-Display-2. These displays are always
    identified as portrait. If used in landscape mode, set the rotation
    value to `90` or `270`.


dl_mode
-------

This sets the download mode. If unset, it defaults to `AUTO`.

Automatic mode selects `PYGAME` for Blinka/PyGame environments.
Otherwise, it uses `STREAM` if `format="bmp"` and `RAM` for "png".

Supported values:

  - `AUTO`: select a suitable mode automatically
  - `STREAM`: create `Bitmap`-object reading directly from the socket
  - `RAM`: buffer the image locally in RAM (using a `BytesIO`-object)
  - `FSCACHE`: download the image to SD or flash storage
  - `PYGAME`: directly create a PyGame surface

Illegal values (e.g. `STREAM` together with format "png") are silently
replaced with `AUTO`.

See [Low Memory Systems (SD caching)](./configuration.md#low-memory-systems)
for details on how to use `dl_mode="FSCACHE"`.


dl_dir
------

The download directory to use. Only relevant for
`dl_mode="FSCACHE"`. Typical values are `/sd`, `/saves` or `/`. The
download directory must exist and must be mounted writable. The last
option `dl_dir="/"` requires a CircuitPython version of at least
10.3.0.

See [Low Memory Systems (SD caching)](./configuration.md#low-memory-systems)
for details on how to configure this feature.


token
-----

Hard-coded device token as provided during discovery and registration. Since
the token is usually saved in NVRAM, it recommended to never use this
attribute.


pairing_code
------------

This code is for one-time use during the alternative registration path. See
the Tesserae documentation for details.


magic
-----

Magic-number for NVRAM access. This is a two-byte integer that
validates the NVRAM does not contain garbage. Changing this value will
restart the registration process at next start.

This attribute should usually be left at its default value.


always_on
---------

If `True`, run in an endless loop. If `False` (default), run in
on/off or on/deep-sleep mode. For on/off, the hardware (via HAL)
has to implement a `shutdown()` method to turn power off.


debug
-----

Print verbose messages while running. Useful for debugging with an
attached console only.


debug_api
---------

Print data passed to and received from the server via the Tesserae
REST-API. Turning this on also only makes sense with an attached
console.


app_name
--------

Blinka/PyGame based systems usually don't have a NVRAM for persisting
the token and etag of the dashboard. `app_config.app_name` will be
used in this case to emulate the NVRAM in
`$HOME/.local/share/<app_name>/nvram.data`.

The default from `src/settings_template.py` uses

   app_config.app_name = f"Tesserae-{disp_name}"

Since the MAC-address is linked to the display-name, this will ensure
stable operation as long as the MAC-address is not reused for different
displays. This only happens if you use one of the fullscreen-variants
(`fullscreen`, `fullscreen90` or `fullscreen270`), because these use
the hardware MAC as the default.


retry_on_fail
-------------

In case of a failure, retry in `run_interval` seconds or (if defined)
at the next time the local schedule fires (see `time_table`
below). Setting `retry_on_fail` to `True` will recover from transient
failures, but if the server is down repeated retries can run down the
battery.

For devices running on wall-power, it is recommended to turn this
option on.


run_interval
------------

The fallback value for always-on systems between polling the server.


time_table
----------

A defined time-table will force local scheduling, otherwise
scheduling is based on server-side information (`next_poll_s`).

A time-table is a list with one entry for every day starting at Monday.
Every item consists of two tuples:

    (h_start, h_end, h_interval), (m_start, m_end, m_interval)

Start and end are inclusive.

This example will force the display to run Mo-Fr, 9-17 every 15 minutes
regardless of server configuration:

    TT_START   = 0
    TT_INT     = 15
    app_config.time_table = [
      ((9,17,1),(TT_START,59,TT_INT)),
      ((9,17,1),(TT_START,59,TT_INT)),
      ((9,17,1),(TT_START,59,TT_INT)),
      ((9,17,1),(TT_START,59,TT_INT)),
      ((9,17,1),(TT_START,59,TT_INT)),
      (None, None),
      (None, None),
  ]

Local scheduling only manages the wakeup of the device, it does not
manage a refresh of any configured dashboards. So either define a
suitable schedule for the dashboards as well, configure a button
mapping or set `app_config.def_w_button = "refresh"` to force a just
in time refresh. The latter only works for a single dashboard and
since refreshing is synchronous it also prolonges the uptime.

As a special case, a time-table without entries will prevent automatic
wakeup:

    app_config.time_table = 7*[(None, None)]

This setup is useful for purely manually driven displays.


lang
----

Override the language code for messages. The default is to use the
value of `LANG` (Blinka/PyGame) or the language of the CircuitPython
firmware.

Currently, this is mandatory for Czech (`app_config.lang="cs"`), since
Czech is not a supported CircuitPython language.


button_names
------------

A list of button names. This list has to have the same length as
the list of hardware-buttons from `hw_config.BUTTONS`. This list maps
the hardware buttons to names known to the Tesserae server, which maps
them to actions.

If unset, the fallback-value is from the HAL (or hw_config), if defined
there.

**Note**: Currently only button names that don't need url-encoding
are supported!


w_button_names
--------------

A list of wake button names. The reason to have two different lists is
that some MCUs only support a limited number buttons that trigger a
wakeup from deep-sleep. The MagTag for example has four buttons but
only two of them can be used for wakeup at the same time.

Values are taken in this order:

  - `app_config.w_button_names`
  - `app_config.button_names`
  - `self.hal.w_button_names`
  - `self.hal.button_names`

So if the HAL or hardware-configuration already provides a suitable
definition, setting it in `app_config` is not necessary.


def_w_button
------------

Button name to send to Tesserae in case of power-on or time-triggered
wakeups. Set `def_w_button = "refresh"` to force a dashboard refresh
on wakeup. Use this feature for client driven scheduling of dashboard
updates. Don't set this for the standard case of server-driven updates.


start_delay
-----------

Add an additional delay after initialization. This allows users to
push a button *after* wakeup but *before* any requests to the server.
The main use-case is for devices with more buttons than wake-enabled
GPIOs (e.g. ESP32-S2).


logger
------

This attribute allows the application to override the default log-writer
for debug-messages.

The attribute must be a method with the signature `def logger(app)`.
This method in turn must return the log-writer with the signature
`def log(src,*args)`.

For an example, see `src/settings_template.py`.


api_timeout
-----------

Socket timeout for API-calls. Increase for slow connections or systems,
e.g. for Tesserae-Cloud.


auto_button
-----------

If `auto_button` is set, the client sends this button every cycle
after idle-processing, but only if no other button was pressed. The
button is not sent after POR/wake, so `auto_button` also needs
`always_on = True`.

Use case: define a lineup with manual ("by hand") scheduling. Setting
`auto_button = "right"` will automatically cycle through the
lineup. The difference to normal scheduling is that the lineup will
only run and render the dashboards when the client is active.
