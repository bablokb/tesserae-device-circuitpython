IR Support (LIRC-Version)
=========================

IR-remote using LIRC is available for Pi appliances only. The infrared remote
control enerates key events for the Tesserae-client.


Prerequisites
-------------

Installing and configuring LiRC is covered by a number of tutorials. The
following steps only describe the absolute minimum, they might or might
not be sufficient for your specific setup.

1. Install the necessary LIRC-packages on the Pi:

    sudo apt-get update
    sudo apt-get install lirc

2. Change `/boot/firmware/config.txt`: add the following line, changing the
GPIO-pin as required:

    dtoverlay=gpio-ir,gpio_pin=17

The following two steps might not be necessary if your remote works with
the default devintput driver.

3. Change the following two lines in `/etc/lirc/lirc_options.conf`:

    [lircd]
    ...
    driver          = default
    device          = /dev/lirc0
    ...

4. Create a lircd-configuration, e.g. using `irremote`. Copy it to
`/etc/lirc/lircd.conf.d` and deactivate (i.e. rename) all existing
configurations in that directory. If `irremote` creates 64-bit keycodes
but claims to use 32 bits, remove the trailing 32 bits from the keycode
definitions.

5. Restart the system after every change to the lircd
configuration. Restarting the service did not do the job.


Testing
-------

Run `irw` and press some buttons on the remote. The program should print
the buttons it detects.

You can also use the test-program `contrib/remote_lirc/keypad_lirc.py`.


Configuration
-------------

Copy `contrib/remote_lirc/keypad_lirc.py` to `src/local`. Paste the contents
of `contrib/remote_lirc/hw_config_lirc.py` to your `settings.py` and adapt
to your needs (keys, mappings).
