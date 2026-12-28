# Extra kernel modules for the MagicX Zero 28

The Zero 28 runs its stock kernel (4.9.191,
`#1 SMP PREEMPT Wed Jan 29 05:14:51 UTC 2025`), which was built without two
things MustardOS needs:

| Module      | Option               | Needed for                           |
| ----------- | -------------------- | ------------------------------------ |
| `loop.ko`   | `BLK_DEV_LOOP`       | Mounting ports and 32-bit libraries  |
| `uinput.ko` | `INPUT_UINPUT`       | Every button other than the D-pad    |

`script/device/module_extra.sh` loads the modules in `board/module_extra` at the
start of boot. It checks `uname -v` against `board/module_build` first and skips
them with a warning on any other kernel.

## How they were built

- `uinput.ko` is `drivers/input/misc/uinput.c` from mainline Linux 4.9.191,
  unmodified.
- `loop.ko` is `drivers/block/loop.c` from the Allwinner 4.9.191 kernel source,
  unmodified. The matching headers need `atomic64_t i_sequence` after
  `i_version` in `struct inode`, which the stock kernel has.
- Both use the kernel's own config, read from its embedded `IKCFG`, with the
  option above set to `m`. `MODVERSIONS` is off, so no symbol CRCs are needed.
- Both were built with an aarch64 GCC and `HOSTCFLAGS=-fcommon`, then stripped
  with `--strip-debug`.

## Checks

- `input-polldev.ko` rebuilt the same way matches the stock one, with the same
  389 instructions and structure offsets.
- `struct request` is 360 bytes in both kernels, and every kernel structure
  offset `loop.ko` uses appears in the stock kernel's own code.

If the kernel is replaced, build it with both options on and remove this folder
and `board/module_extra`.
