# Boot sources

Each device's kernel and bootloader parts are in `device/<device>/boot/`.

```sh
./roux boot list                 # devices and what each one builds
./roux boot build rg35xx-h       # into workspace/boot/rg35xx-h
./roux boot build all
# the base kit's boot partition, to compare against
./roux boot unpack rg35xx-h
```

## Allwinner (H700, A133)

- `device.dts` is the device tree, compiled to `dtb.bin`.
- `boot_package.cfg` says what `dragonsecboot` packs into `boot_package.fex`
  (U-Boot, monitor, SCP or dtbo, dtb).
- `bootimg.json` is the Android boot image header, kernel command line included.
- `kernel.xz` and `ramdisk.gz` are the vendor kernel and ramdisk.
- `boot0.img.xz`, `env.img.xz`, `u-boot.bin.xz`, `monitor.bin.xz`, `scp.bin.xz`
  and `dtbo.bin.xz` are vendor pieces.
- Out comes `boot0.img`, `boot_package.fex`, `env.img`, `boot.img`, `dtb.bin`
  and `SHA256SUMS`.

## Rockchip (RK3326, RK3576)

- `boot.json` names the kernel recipe, from `packages/recipes/kernel/`, and the
  device tree.
- Kernel configs and extra device trees sit in `packages/files/linux-rk3326`
  and `packages/files/linux-rk3576`.
- `idbloader.img.xz`, `uboot.img.xz` or `u-boot.img.xz` and `resource.img.xz`
  are the vendor bootloaders.
- `boot.ini` or `extlinux.conf`, logos, and vendor modules in `boot/modules/`.
- Out comes `boot/` (Image, device tree, boot files), `bootloader/`
  and `lib/modules/<version>/`.
- The V10's U-Boot draws its version over the boot logo.
  `python3 lib/release/uboot.py loader.img` stops that, run on the `loader.img`
  from `./roux base unpack`.

## Actions (ATM7039S)

- `boot.json` names the kernel recipe, the device tree, the load address and the
  kernel command line.
- The kernel is Linux 3.10, built with GCC 4.9 from `host-gcc-legacy`. Its
  settings and device trees are in `packages/files/linux-atm7039`.
- Out come `uImage`, `ramdisk.img`, `kernel.dtb` and `uEnv.txt` for the FAT
  partition. U-Boot needs all four.
- `ramdisk.img` holds `rootcheck`, which repairs the root partition before
  startup.
- `fbcon=map:2` names a screen the device doesn't have, which keeps text off the
  logo. Never use `map:1`: that is HDMI, which has no memory at startup, so the
  kernel crashes.
- To watch it start, edit `uEnv.txt` on the card. Take out `quiet`, `loglevel=3`
  and `fbcon=map:2`, then add `console=tty0`. U-Boot always adds
  `console=ttyS3`, so without `console=tty0` the kernel only prints to the
  serial port.
- U-Boot shows `boot_logo.bmp.gz` at power-on and `charger_logo.bmp.gz` while
  charging.
- The vendor U-Boot stays in the base kit, taken from the muOS 2311 card image.

## Devices still to come

- `mgx-zero40`, `pwk-v20`, `pwk-v90s` and `xu20-v32` have boot sources but no
  base kit or `device.conf` yet.
