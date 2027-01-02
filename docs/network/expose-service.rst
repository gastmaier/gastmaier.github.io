.. _expose-service:

Using Fritz DNS to expose services
==================================

MyFRITZ! can give a service on your home network its own DNS name. Use the
**device** address, ``rpi5.<myfritz-id>.myfritz.net``, rather than the router
address, ``<myfritz-id>.myfritz.net``.

This example exposes Pi Roam on TCP ``33565``. The Fritz!Box in this setup
is only reachable via IPv6.

On the Fritz!Box
----------------

1. Go to **Internet > Freigaben > Portfreigaben** and select the device
   running the service. If it appears twice, pick the interface you want
   to use. For the **IPv6 Interface-ID**, enter the last four groups of the
   device's non-temporary global IPv6 address. For Ethernet on the Pi::

      ip -6 addr show dev end0 scope global

2. Under **Neue Freigabe**, select **MyFRITZ!-Freigabe** and **Andere
   Anwendung**. Set **Schema** to ``https://`` and **Port an Gerät** to
   ``33565``. Apply the settings, then reopen the share to copy its
   **MyFRITZ!-Adresse**.
3. If the share does not list a port under **Port extern vergeben IPv6**,
   add a **Portfreigabe** for the same device: **Andere Anwendung**, **TCP**,
   ``33565`` to ``33565``, and **Internetzugriff über IPv6**. Apply and
   verify that ``33565`` appears in the IPv6 column. Do not enable
   *Exposed Host*.

On the Pi
---------

1. Make sure the service listens on IPv6. For Pi Roam behind Caddy, add a
   site for the MyFRITZ! hostname without removing the existing LAN sites::

      https://rpi5.<myfritz-id>.myfritz.net:33565 {
          bind tcp4/0.0.0.0 tcp6/[::]
          tls internal
          reverse_proxy 127.0.0.1:33564
      }

2. Restart Caddy. In Pi Roam's **Public address** settings, add
   ``rpi5.<myfritz-id>.myfritz.net:33565``, including the port. With
   ``tls internal``, the client must trust Caddy's CA. Pi Roam still handles
   sign-in.
3. Check that the hostname's ``AAAA`` record points to the Pi. From another
   IPv6 network, with WireGuard off, open
   ``https://rpi5.<myfritz-id>.myfritz.net:33565/``. Keep ``:33565`` in the
   URL; the share does not use the default HTTPS port.
