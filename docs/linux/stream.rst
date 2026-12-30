Game streaming
==============

With a proper :ref:`VPN <vpn>` and :ref:`wol` and a 30Mbps internet connection
allows to stream in 1080p.

I use `Sunshine <https://sunshine.lizardbyte.dev/>`__ (backend) with `Moonlight
<https://moonlight-stream.org/>`__ (front-end), with WireGuard VPN on my router
(no "somebody else server" as a bridge)

Basic install
-------------

At your desktop/server, grab `Sunshine latest
<https://github.com/SunshineStream/Sunshine/releases/latest>`__ then follow the
`getting started guide
<https://docs.lizardbyte.dev/projects/sunshine/latest/md_docs_2getting__started.html>`__,
then, for each device (laptop, phone, ...), install the `moonlight application
<https://github.com/moonlight-stream/moonlight-docs/wiki/Setup-Guide>`__.

Display & input
---------------

By default, Sunshine/Moonlight will reuse the running desktop session (e.g.
GNOME), which is quite inconvenient: games open on your desktop and you risk
remotely "leaking" other applications you have open.

To solve this, I provide Sunshine a virtual monitor with
`Sway Wayland <https://swaywm.org/>`__
(`Valve's Gamescope <https://github.com/ValveSoftware/gamescope>`__ lacks
`wlr screencopy <https://wayland.app/protocols/wlr-screencopy-unstable-v1>`__
at the time of writing, and you can re-use Sway for other headless use-cases),
with Wayland over XWayland where supported (e.g., Cyberpunk 2077).

The ``~/.config/sway-headless/config`` I use is::

    output HEADLESS-1 mode 1920x1080@60Hz
    input * events disabled
    input "4617:2:libvirtualhid_Keyboard" events enabled
    input "4617:3:libvirtualhid_Mouse" events enabled
    input "4617:3:libvirtualhid_Mouse_(Absolute)" events enabled
    input "4617:4:libvirtualhid_Touchscreen" events enabled
    input "1356:3302:Wireless_Controller_Touchpad" events enabled
    exec bash ~/.config/sway-headless/fullscreen.sh
    exec sunshine ~/.config/sway-headless/sunshine.conf
    exec steam -gamepadui

And ``~/.config/sway-headless/sunshine.conf``::

    capture = wlr
    keyboard = enabled
    mouse = enabled
    controller = enabled
    gamepad = ds5

The ``ds5`` is for my PS5 DualSense controllers (tested with multiple
controllers on Linux and Android).

On my system libseat's ``noop`` backend assumes ``seat0``, so I put Sunshine's
virtual devices on a separate seat, in ``~/.config/sway-headless/seat-name.c``::

    struct libseat;
    const char *libseat_seat_name(struct libseat *seat)
    {
        (void)seat;
        return "seat-sunshine";
    }

Compile it as your regular user::

    cc -shared -fPIC -o ~/.config/sway-headless/seat-name.so ~/.config/sway-headless/seat-name.c

Check your GPUs and the groups that own their render nodes:

.. code-block:: console

   $ lspci | grep -Ei 'VGA|3D|Display'
     03:00.0 VGA ... [AMD/ATI] Navi 48 [Radeon RX 9070/9070 XT/9070 GRE] (rev c0)
     0f:00.0 VGA ... [AMD/ATI] Granite Ridge [Radeon 610M] (rev c5)
   $ ls -l /dev/dri/by-path/*-render /dev/dri/renderD*
      /dev/dri/by-path/pci-0000:03:00.0-render -> ../renderD128
      /dev/dri/by-path/pci-0000:0f:00.0-render -> ../renderD129
     crw-rw----+ 1 root render 226, 128 Dec 23 09:07 /dev/dri/renderD128
     crw-rw----+ 1 root render 226, 129 Dec 23 09:07 /dev/dri/renderD129

For my AMD GPU I append the following to ``~/.config/sway-headless/sunshine.conf``.
Replace the render path here and in ``WLR_RENDER_DRM_DEVICE`` below with yours::

    encoder = vaapi
    adapter_name = /dev/dri/by-path/pci-0000:03:00.0-render

And in ``/etc/modules-load.d/sunshine.conf``::

    uinput
    uhid

To not touch your main session audio create a PipeWire instance with
``~/.config/sway-headless/audio.sh``::

    #!/bin/bash
    set -eu
    export XDG_RUNTIME_DIR="${RUNTIME_DIRECTORY:?}"
    export PIPEWIRE_RUNTIME_DIR="$XDG_RUNTIME_DIR" PIPEWIRE_CONFIG_DIR=/usr/share/pipewire
    export PULSE_RUNTIME_PATH="$XDG_RUNTIME_DIR/pulse"
    export PULSE_SERVER="unix:$PULSE_RUNTIME_PATH/native"
    export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config" XDG_STATE_HOME="$XDG_RUNTIME_DIR/state"
    mkdir -p "$PULSE_RUNTIME_PATH" "$XDG_CONFIG_HOME" "$XDG_STATE_HOME"
    pipewire &
    until [[ -S "$XDG_RUNTIME_DIR/pipewire-0" ]]; do sleep 0.1; done
    wireplumber -p policy &
    pipewire-pulse &
    until [[ $(pactl get-default-sink 2>/dev/null) == auto_null ]]; do sleep 0.1; done
    systemd-notify --ready
    wait -n
    exit 1

And ``~/.config/systemd/user/sunshine-audio.service``::

    [Service]
    Type=notify
    NotifyAccess=all
    RuntimeDirectory=sunshine-audio
    RuntimeDirectoryMode=0700
    UnsetEnvironment=DISPLAY WAYLAND_DISPLAY PIPEWIRE_REMOTE PULSE_SINK PULSE_SOURCE
    ExecStart=/bin/bash %h/.config/sway-headless/audio.sh
    TimeoutStartSec=15
    Restart=on-failure
    RestartSec=3

And ``~/.config/sway-headless/fullscreen.sh`` to focus and fullscreen games
whose window class or Wayland app ID matches ``steam_app_<id>``:

.. code-block:: bash

    #!/bin/bash
    declare -A seen
    swaymsg -m -r -t subscribe '["window"]' |
        jq --unbuffered -r '
            select(.change == "new" or .change == "title") | .container
            | select((.name // "") != "")
            | select((.window_properties.window_type // "normal") == "normal")
            | select(.window_properties.transient_for == null)
            | select((.app_id // .window_properties.class // "")
                     | test("^steam_app_[0-9]+$")) | .id' |
        while read -r id; do
            [[ ${seen[$id]:-} ]] && continue
            seen[$id]=1
            sleep 1
            swaymsg -q "[con_id=$id] fullscreen enable, focus"
        done

Finally, ``~/.config/systemd/user/sway-headless.service``::

    [Unit]
    Description=Headless Sway for game streaming
    Requires=sunshine-audio.service
    After=sunshine-audio.service

    [Service]
    UnsetEnvironment=DISPLAY WAYLAND_DISPLAY PIPEWIRE_REMOTE PULSE_SINK PULSE_SOURCE
    Environment=PIPEWIRE_RUNTIME_DIR=%t/sunshine-audio
    Environment=PULSE_SERVER=unix:%t/sunshine-audio/pulse/native
    Environment=SWAYSOCK=%t/sway.sock
    RuntimeDirectory=sway-sunshine-input
    RuntimeDirectoryMode=0700
    Environment=WLR_BACKENDS=headless,libinput WLR_HEADLESS_OUTPUTS=1
    Environment=LIBSEAT_BACKEND=noop WLR_LIBINPUT_NO_DEVICES=1
    Environment=XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=sway
    Environment=WLR_RENDER_DRM_DEVICE=/dev/dri/by-path/pci-0000:03:00.0-render
    ExecStartPre=/bin/bash -c 'until [[ -w "$WLR_RENDER_DRM_DEVICE" && -w /dev/uinput && -w /dev/uhid ]]; do sleep 1; done'
    TimeoutStartSec=90
    ExecStart=/lib64/ld-linux-x86-64.so.2 --preload %h/.config/sway-headless/seat-name.so /usr/bin/sway -c %h/.config/sway-headless/config
    ExecStopPost=/usr/bin/rm -f %t/sway.sock
    Restart=on-failure
    RestartSec=3

    [Install]
    WantedBy=default.target

Quit Steam and disable the regular Sunshine service first (on my system
it's called ``app-dev.lizardbyte.app.Sunshine.service``), then enable Sway
for the next boot:

.. code-block:: bash

   pgrep -u "$USER" -x steam >/dev/null && steam -shutdown
   systemctl --user disable --now app-dev.lizardbyte.app.Sunshine.service
   systemctl --user daemon-reload
   systemctl --user enable sway-headless.service

With `GE-Proton11-20 26.12.2026 <https://github.com/GloriousEggroll/proton-ge-custom/releases/tag/GE-Proton11-20>`__
(both Wayland + Steam Input support) under ``~/.local/share/Steam/compatibilitytools.d/``,
set the games to use it (*Properties > Compatibility*) and under *Launch Options*
``PROTON_ENABLE_WAYLAND=1 %command%``.

For access to the GPU and controllers while logged out, I use a few udev rules.
First, enable your user manager at boot::

   sudo loginctl enable-linger "$USER"

I use a ``virtual-inputs`` group. If you reuse your private user group,
skip ``groupadd`` and replace ``virtual-inputs`` in ``usermod`` and the
rules below with your group's name::

   sudo groupadd --system virtual-inputs
   sudo usermod -aG render,virtual-inputs "$USER"

Access to ``/dev/uinput`` and ``/dev/uhid`` allows creating input devices on the host.

In ``/etc/udev/rules.d/85-sunshine-headless-input.rules``, replace ``1000``
with the output of ``id -u``. The directory I test for only exists while
the headless service is running::

    ACTION!="add|change", GOTO="sunshine_headless_end"
    SUBSYSTEM!="input", GOTO="sunshine_headless_end"
    TEST!="/run/user/1000/sway-sunshine-input", GOTO="sunshine_headless_end"
    KERNEL=="input*", ATTR{name}=="Wireless Controller Touchpad", IMPORT{parent}="HID_PHYS"
    KERNEL=="event*", ATTRS{name}=="Wireless Controller Touchpad", IMPORT{parent}="HID_PHYS"
    ENV{HID_PHYS}=="libvirtualhid/uhid/054c:0ce6/*", ENV{ID_SEAT}="seat-sunshine", TAG-="seat"
    DEVPATH!="/devices/virtual/input/input*", GOTO="sunshine_headless_end"
    KERNEL=="input*", ATTR{id/vendor}=="1209", ATTR{name}=="libvirtualhid *", ENV{ID_SEAT}="seat-sunshine", TAG-="seat"
    KERNEL=="event*", ATTRS{id/vendor}=="1209", ATTRS{name}=="libvirtualhid *", ENV{ID_SEAT}="seat-sunshine", TAG-="power-switch", RUN+="/usr/bin/setfacl -m g:virtual-inputs:rw $devnode"
    LABEL="sunshine_headless_end"

Create ``/etc/udev/rules.d/87-sunshine-boot.rules``::

    ACTION!="add|change", GOTO="sunshine_boot_end"
    SUBSYSTEM=="misc", KERNEL=="uinput|uhid", RUN+="/usr/bin/setfacl -m g:virtual-inputs:rw $devnode"
    SUBSYSTEM=="hidraw", KERNEL=="hidraw*", IMPORT{parent}="HID_PHYS"
    SUBSYSTEM=="input", KERNEL=="input*|event*|js*", IMPORT{parent}="HID_PHYS"
    ENV{HID_PHYS}=="libvirtualhid/uhid/*", KERNEL=="hidraw*|event*|js*", RUN+="/usr/bin/setfacl -m g:virtual-inputs:rw $devnode"
    SUBSYSTEM=="input", KERNEL=="event*|js*", DEVPATH=="/devices/virtual/input/input*", ATTRS{name}=="Microsoft X-Box 360 pad [0-9]*|Steam Virtual Gamepad*", RUN+="/usr/bin/setfacl -m g:virtual-inputs:rw $devnode"
    LABEL="sunshine_boot_end"

Reboot to apply the groups, modules and udev rules;
and that's it, enjoy >200GB + ray tracing on any screen and on the go.