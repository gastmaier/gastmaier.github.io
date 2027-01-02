Router tricks
=============

A few tips for accessing your home network with a FRITZ!Box 7583.

.. _wol:

Wake-on-LAN
-----------

Waking up your computer is a big deal; I personally use a lot deep sleep (s3)
and from hibernate for my desktop.

Normally you would use a server in the same network, like a raspberry pi,
to broadcast the wake on lan payload. However, if your server is a VPS,
you won't be able to yield the request.

Conveniently, the Fritz!Box router allow to yield those message:

.. code-block:: bash

   FRTIZ_USER=fritz****
   FRITZ_TOKEN=****
   PC_MAC_ADDR=<pc mac address>
   wget -qO- --timeout=10 --tries=1 \
     --user="$FRITZ_USER" --password="$FRITZ_TOKEN" \
     --header='Content-Type: text/xml; charset=utf-8' \
     --header='SOAPAction: "urn:dslforum-org:service:Hosts:1#X_AVM-DE_WakeOnLANByMACAddress"' \
     --post-data='<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:X_AVM-DE_WakeOnLANByMACAddress xmlns:u="urn:dslforum-org:service:Hosts:1"><NewMACAddress>$PC_MAC_ADDR</NewMACAddress></u:X_AVM-DE_WakeOnLANByMACAddress></s:Body></s:Envelope>' http://192.168.178.1:49000/upnp/control/hosts

Store ``FRTIZ_TOKEN`` in your VPS secret store alongside the ``FRITZ_USER`` and ``PC_MAC_ADDR``.
At Benutzer hinzufügen you can add a user only for the VPS.
You may also want to adjust ``192.168.178.1``.

To reach your router, check the next session.

.. _vpn:

Wireguard VPN
-------------

Your Fritz!Box has a built-in `WireGuard <https://www.wireguard.com/>`__ with DNS
resolution free of charge, simply follow
`WireGuard in FRITZ!OS einrichten | Frag FRITZ! 98  <https://www.youtube.com/watch?v=b88Pg7p7W8A&t=117s>`__.

WireGuard is the basis of the now famous "Tailscale", but without your keys
being owned by a foreign company or being forced to use their fork.
If you distrust Fritz! itself, you can also take the conservative approach
of hosting your on WireGuard in a server in your local network; for
the DNS resolution, `Duck DNS <https://www.duckdns.org/>`__ also works.

If you frequently must access the network **from** a IPv4-only provider, like
Odido, be aware that your provider may be under DS-Lite, only IPv6 reachable;
in this case either check if your provider can put you in Dual-Stack for reachable
IPv4, or relay through a VPS **with** reachable IPv4.

.. _expose-service:

Using Fritz DNS to expose services
----------------------------------

MyFRITZ! can give a service on your home network its own DNS name. Use the
**device** address, ``rpi5.<myfritz-id>.myfritz.net``, rather than the router
address, ``<myfritz-id>.myfritz.net``.

This example exposes Pi Roam on TCP ``33565``. The Fritz!Box in this setup
is only reachable via IPv6.

On the Fritz!Box
~~~~~~~~~~~~~~~~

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
~~~~~~~~~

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
