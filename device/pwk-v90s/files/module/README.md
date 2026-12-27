# Powkiddy V90S kernel modules

Taken from the stock V90S card, built for its kernel (4.9.191 #17 of
13 May 2025), with the debug data stripped. The A133 rootfs carries modules
built for the TrimUI kernel (#535), which this kernel cannot use.

- `pvrsrvkm.ko` and `dc_sunxi.ko` drive the PowerVR GPU and the display. They
  are release 1.19@6345021, the same as the firmware and user libraries in the
  A133 rootfs, so there is no `../gpu` folder here.
- `sunxi-backlight.ko` drives the panel backlight and is loaded after
  `dc_sunxi`.
- `8821cu.ko` is the driver for RTL8821CU USB Wi-Fi adapters.

The PowerVR modules are Dual MIT/GPL and the other two are GPL. If the V90S
kernel is ever replaced, these must be rebuilt for the new kernel.
