.. _hibernate:

Hibernate with Secure Boot
==========================

Upstream Linux
`does not allow hibernation in lockdown mode <https://github.com/torvalds/linux/blob/v7.4/kernel/power/hibernate.c>`_,
And ``CONFIG_LOCK_DOWN_IN_SECURE_BOOT=y`` maps secure boot to lockdown, meaning
that, for most distros, hibernation means disabling secure boot.

The upstream reasoning for the restriction is that a hibernation image on swap
can be tampered, and on the next restore, whatever was changed will run.

On the other hand, Windows just lets you hibernate with Secure Boot on and
BitLocker off. openSUSE Leap (but not Tumbleweed) applies a
`patch <https://github.com/SUSE/kernel-source/blob/SL-16.0/patches.suse/0011-PM-hibernate-require-hibernate-snapshot-image-to-be-.patch>`_
to enable hibernation under lockdown by authenticating
the hibernation image under swap with and EFI-backed key.

I would say openSUSE's approach is the best we can get, and in this post,
I'll show how to apply the openSUSE patch to Ubuntu.

Porting the patch
-----------------

The patch was ported to bump from the base kernel release v6.12 to v7.0 and to
accomodate Ubuntu's patches on top.

Notally, for v7.0 bump, ``EFI_STATUS_STR`` -> ``efi_status_to_str``, and
Ubuntu patches for its own EFI status helper, x86 boot setup and taint reporting:

.. literalinclude:: lee-series-to-ubuntu.patch
   :language: diff

Clone, apply, build, and sign
-----------------------------

Follow `Canonical's guide to building an Ubuntu Linux kernel <https://ubuntu.com/kernel/docs/how-to/develop-customise/build-kernel/>`_
to enable APT source repositories and install the build dependencies.

Clone the ubuntu kernel overlay and apply the patches:

.. code-block:: bash

   git clone --depth 1 --branch Ubuntu-7.0.0-48.48 \
     https://git.launchpad.net/~ubuntu-kernel/ubuntu/+source/linux/+git/resolute \
     linux-ubuntu && cd $_

   suse=https://raw.githubusercontent.com/SUSE/kernel-source/883e0a8805272dcece801854f9e62c1a491c73c9/patches.suse
   while read -r mode patch; do
     curl -fsSL "$suse/$patch" -o ../suse-current.patch || exit 1
     if [ "$mode" = rebase ]; then
       git apply --reject --whitespace=nowarn ../suse-current.patch || test "$?" -eq 1 || exit 1
     else
       git apply --whitespace=nowarn ../suse-current.patch || exit 1
     fi
   done <<'PATCHES'
   rebase 0001-security-create-hidden-area-to-keep-sensitive-data.patch
   apply  0002-hibernate-avoid-the-data-in-hidden-area-to-be-snapsh.patch
   rebase 0005-efi-generate-secret-key-in-EFI-boot-environment.patch
   apply  0006-efi-allow-user-to-regenerate-secret-key.patch
   rebase 0007-PM-hibernate-encrypt-hidden-area.patch
   rebase 0008-PM-hibernate-Generate-and-verify-signature-for-snaps.patch
   apply  0009-PM-hibernate-prevent-EFI-secret-key-to-be-regenerate.patch
   rebase 0010-PM-hibernate-a-option-to-request-that-snapshot-image.patch
   apply  0011-PM-hibernate-require-hibernate-snapshot-image-to-be-.patch
   apply  0001-efi-do-not-automatically-generate-secret-key.patch
   apply  0001-efi-remove-EFI-secret-key-when-booting-with-secure-b.patch
   PATCHES

   curl -fsSL https://gastmaier.github.io/linux/hibernate/lee-series-to-ubuntu.patch \
     -o ../lee-series-to-ubuntu.patch &&
   git apply ../lee-series-to-ubuntu.patch &&
   find . -name '*.rej' -delete

I used ABI ``999`` so the kernel installs alongside the stock one as
``7.0.0-999-generic``.

In the Ubuntu build, adjust the package annotation for the kernel settings:

.. code-block:: bash

   sed -i '1s/7\.0\.0-48\.48/7.0.0-999.48/' debian.master/changelog
   chmod a+x debian/scripts/* debian/scripts/misc/*
   for option in EFI_SECRET_KEY HIDDEN_AREA HIBERNATE_VERIFICATION \
                 HIBERNATE_VERIFICATION_FORCE LOCK_DOWN_IN_SECURE_BOOT; do
     python3 debian/scripts/misc/annotations --file debian.master/config/annotations \
       --arch amd64 --flavour generic --config "CONFIG_$option" --write y
   done

   export do_linux_main_modules_depends=false
   export DEB_BUILD_OPTIONS="parallel=$(nproc) noddebs"
   fakeroot debian/rules clean
   fakeroot debian/rules do_dbgsym_package=false binary-headers binary-generic

Next, sign the kernel inside the image package. ``sbsign`` and ``sbverify``
come from the ``sbsigntool`` package.

.. code-block:: bash

   sudo apt install sbsigntool mokutil
   keydir="$HOME/.local/share/ubuntu-hibernate-signing"
   install -d -m 0700 "$keydir"
   if [ ! -e "$keydir/kernel.key" ]; then
     (umask 077; openssl req -new -x509 -newkey rsa:3072 -nodes -sha256 -days 730 \
        -subj '/CN=Local Ubuntu Kernel Signing/' \
        -addext 'keyUsage=critical,digitalSignature' \
        -addext 'extendedKeyUsage=codeSigning' \
        -keyout "$keydir/kernel.key" -out "$keydir/kernel.pem")
   fi
   openssl x509 -in "$keydir/kernel.pem" -outform DER -out "$keydir/kernel.der"

   pkg=linux-image-unsigned-7.0.0-999-generic_7.0.0-999.48_amd64.deb
   staging=$(mktemp -d)
   dpkg-deb -R "../$pkg" "$staging/image"
   image="$staging/image/boot/vmlinuz-7.0.0-999-generic"
   sbsign --key "$keydir/kernel.key" --cert "$keydir/kernel.pem" \
     --output "$image.signed" "$image"
   chmod --reference="$image" "$image.signed"
   mv "$image.signed" "$image"
   sbverify --cert "$keydir/kernel.pem" "$image"
   (cd "$staging/image"; find . -path ./DEBIAN -prune -o \
      -type f -printf '%P\0' | sort -z | xargs -0r md5sum > DEBIAN/md5sums)
   mkdir -p ../signed
   dpkg-deb --root-owner-group -Zzstd --build "$staging/image" "../signed/$pkg"
   rm -r -- "$staging"

   sudo apt install "../signed/$pkg" \
     ../linux-modules-7.0.0-999-generic_7.0.0-999.48_amd64.deb \
     ../linux-headers-7.0.0-999_7.0.0-999.48_all.deb \
     ../linux-headers-7.0.0-999-generic_7.0.0-999.48_amd64.deb
   sudo mokutil --import "$keydir/kernel.der"

Reboot, choose **Enroll MOK** in MOK Manager, and enter the one-time password
you just set. Then boot ``7.0.0-999-generic`` in GRUB and check it with
``uname -r``. Keep the stock kernel available as a fallback.

Finally, regen the secret key:

.. code-block:: console

   $ echo 1 | sudo tee /sys/firmware/efi/secret-key/regen
   $ sudo reboot

Ensure GRUB has the correct UUID too, along the lines::

   resume=UUID=<filesystem-uuid> resume_offset=<offset-in-kernel-pages>

If changed, do ``sudo update-grub`` and reboot.
