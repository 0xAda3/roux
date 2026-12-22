<p align="center">
  <img src="docs/logo.png" alt="Roux" width="640">
</p>

- Builds the MustardOS root filesystem and device images from source.
- Recipes describe each package, and cookbooks pick the packages and settings
  for an image.
- Builds its own cross toolchain and caches sources for offline builds.
- Uses each device's stock kernel, modules and boot files, or the Roux kernel
  on devices without a stock one, such as the RG300X.
- Rejects any package that installs systemd.

## Quick start

1. Install the programs listed in [Requirements](#requirements).
2. Run `./roux setup` from the Roux folder to check the host and fetch the
   other MustardOS repositories.
3. Run `./roux devices` to find your device's name.
4. Run `./roux release RG35XX-H`, with your device's name, to build its image.
5. Put a card in and run `./roux flash RG35XX-H /dev/sdX` to write the image.

- Run `./roux` on its own to do all of this from a menu instead.
- First builds take a while to compile the toolchain and every package, and
  later builds reuse them.
- Images go in `workspace/device`, with compressed copies in
  `workspace/compress`.
- `./roux release all` builds every supported device.
- Start with [Adding a device](#adding-a-device) for an unsupported one.

## How it works

1. A recipe in `packages/recipes/` says how to build one package.
2. A list in `packages/sets/` or `packages/cookbooks/` picks the packages for
   an image.
3. A platform in `device/platform/` covers every device with the same chip.
4. A device in `device/` names its platform and anything it does differently.
5. `./roux image DEVICE` builds the packages and puts them on the device's base
   kit from `device/<device>/base/`.

| To change                      | Edit                                       |
| ------------------------------ | ------------------------------------------ |
| How a package builds           | `packages/recipes/<group>/<package>.roux`  |
| A package's code               | `packages/patches/<package>/`              |
| What goes in an image          | `packages/cookbooks/<name>.list`           |
| One device's hardware          | `device/<device>/settings.json`            |
| Default hardware settings      | `device/common/settings.json`              |
| How one device's image is made | `device/<device>/device.conf`              |
| Its kernel, boot and modules   | `device/<device>/files/`                   |
| Every device with one chip     | `device/platform/<platform>/platform.conf` |
| Your own machine's build       | `config/local.conf`                        |

## Adding a device

```sh
# read its stock card into a base kit
./roux base rip MY-HANDHELD /dev/sdX

# name its platform, and see what is left to do
./roux device add MY-HANDHELD a133

# build it, then write it to a card
./roux image MY-HANDHELD
./roux flash MY-HANDHELD /dev/sdX
```

- Run `./roux devices` to find a device with the same chip, and use
  its platform.
- `device add` copies the hardware settings of a device with the same chip
  into `device/<device>/settings.json`, ready for you to correct.
- `./roux device settings DEVICE` prints every setting it ends up with.
- Emulator button maps go in `internal/device/<device>/control`.
- `device/README.md` explains the files.
- A new chip also needs `device/platform/<platform>/platform.conf` and its
  vendor GPU files in `packages/files/vendor/<platform>`.

## Getting help

```sh
# first steps and the main options
./roux -h

# every command
./roux help all

# one command
./roux flash -h
```

- Incorrect or missing arguments print the usage of that command.
- Unknown commands print the first steps.
- Highlight a menu option to see what it does and its command.

## Requirements

Runs on any Linux host with these programs, whatever the distribution:

- GCC 11 or newer (`cc`, `gcc` and `g++`), able to build programs that run.
- GNU Make 4.0 or newer and Python 3.9 or newer.
- `awk`, `patch`, `git` and `curl` with HTTPS support.
- `tar`, `gzip`, `xz` and `bzip2` to unpack source archives.
- `sha256sum`, `dd` and `flock`.

Roux builds its other tools itself on the first run, such as CMake, Ninja,
Perl, ccache and squashfs-tools.

Install these as well for the commands that use them:

- `./roux shrink` and `./roux release` need `pv` and `transmission-create`.
- `./roux verify` runs without root when `fuse2fs` is installed.
- `./roux base rip` needs `setfacl`.
- `./roux flash` needs `setfacl`, `lsblk` and `udisksctl`.
- `./roux frontend push` needs `ssh` or `adb`.
- `./roux emulate run` and the Emulation menu need `qemu-system-x86_64`.

Install everything, optional programs included:

```sh
# Debian, Ubuntu and Linux Mint
sudo apt install build-essential python3 gawk patch curl git xz-utils bzip2 \
	pv transmission-cli fuse2fs acl openssh-client qemu-system-x86

# Fedora
sudo dnf install @c-development @development-tools python3 gawk patch \
	curl git xz bzip2 pv transmission-common e2fsprogs acl \
	openssh-clients qemu-system-x86

# Arch Linux and Manjaro
sudo pacman -S --needed base-devel python gawk patch curl git xz bzip2 \
	pv transmission-cli e2fsprogs acl openssh qemu-system-x86

# openSUSE
sudo zypper install pattern:devel_basis gcc-c++ python3 gawk patch curl \
	git xz bzip2 pv transmission-utils fuse2fs acl openssh-clients qemu-x86
```

- Keep the Roux folder and its workspace on a Linux
  file system such as ext4, Btrfs or XFS, in paths without spaces.
- Don't run Roux as root, or it leaves root-owned files behind.
- 32-bit targets such as armhf and mipsel also need a host compiler for 32-bit
  programs: `gcc-multilib` on Debian, `glibc-devel.i686 libgcc.i686` on
  Fedora, `lib32-glibc lib32-gcc-libs` on Arch and
  `glibc-devel-32bit libgcc_s1-32bit` on openSUSE.
- `./roux setup --check` checks the host offline and changes nothing.
- When the host check fails, it writes the commands it ran and their output
  to `workspace/output/diagnostics/host-check.txt`. Attach that file to a
  bug report.
- `./roux health` checks the host and the tools Roux has built, and names any
  to rebuild after a host upgrade.
- Other tools, such as Meson, Ninja and curl, build into
  `workspace/output/host`.
- Nothing gets installed on the host, and `sudo` never runs for you.
- `lib/host/host.list` holds the program list and package names.

## Flashing a card

```sh
# a device's image from workspace/device
./roux flash RG35XX-H /dev/sdX

# the image of one cookbook, with the short option
./roux flash -c low-fat-mustard rg300x /dev/sdX

# any .img or .img.xz file
./roux flash workspace/compress/IMAGE.img.xz /dev/sdX
```

- Shows the image, the card's model, size and partitions, then asks you to
  type the card's name before writing.
- `-y` or `--yes` skips that question, but that's on you.
- Offers only whole removable, USB or SD disks big enough for the image.
- Refuses read only cards and any disk with a partition mounted outside
  `/run/media` or `/media`, and tries hard never to offer the host's disks.
- Reads the card back after writing and checks it against the image, unless
  you add `-n` or `--no-verify`.
- Grants write access to a locked card with `sudo`, then removes it again.
- Set `ROUX_SUDO=pkexec` or `ROUX_SUDO=doas` in `config/local.conf` to use
  one of those instead.
- Flash an image to a card, in the menu, picks the device, image and card.

## Using the menu

- Run `./roux` to open the menu.
- Arrow keys move, Enter chooses, Esc goes back and `?` lists every key on the
  current screen.
- Press `/` or click Filter to search a long list, Enter to keep the filter and
  Esc to clear it.
- `v` shows only ticked items in a checklist, and `p` ticks a whole platform
  in the device list.
- `n` and `p` jump to the next and previous error in a saved log.
- Newer package releases show above the keys, and F2 opens Package updates.
- Before images build, Roux shows how many packages each platform needs and
  about how long they will take.
- Settings > Architecture and platform picks the build target, and the menu
  remembers it.
- Settings > All settings changes anything about how Roux builds.
- `ROUX_TUI=plain ./roux` uses numbered prompts instead.

The main menu shows icons in terminals that can draw Sixel pictures. For other
terminals, add a small font that holds only the icons:

```sh
./roux icons add
```

- Your terminal keeps its own font, and `./roux icons remove` undoes it.
- Open a new terminal window if the icons show as boxes.
- Over SSH, add the font on the computer you are sitting at, then set
  `ROUX_ICONS` to `font` where Roux runs.
- Set `ROUX_ICONS` to `no` to hide them.
- The icons come from the MustardOS theme, and are drawn by
  [Lineicons](https://lineicons.com).

## While Roux is running

Only one Roux can run at a time. Starting another shows what the first one is
doing, and offers to watch it or stop it.

```sh
# follow the running build without affecting it
./roux watch

# stop it and remove what it left unfinished
./roux stop
```

- Watching is read-only. Tab and Enter open a package's own log, and Esc leaves.
- Stopping keeps every finished package and image, so the next build carries
  on from there.

## Command line

```sh
# cross toolchain for aarch64
./roux toolchain

# a package and everything it needs
./roux build pipewire

# what a build would rebuild and why
./roux -p h700 plan @base

# packages/sets/audio.list as a runtime tree, then as a tarball
./roux rootfs audio
./roux overlay audio

# another architecture, platform or device
./roux -a x86_64 toolchain
./roux -p h700 overlay audio
./roux -b tui-smpro-s overlay audio

# check the libretro core recipes and package dependencies
./roux check-cores
./roux check-deps

# every recipe, any newer upstream version, and moving to it
./roux list
./roux updates
./roux updates --failed
./roux bump portmaster
```

- Commands build for `aarch64` unless given `-a`, `-p` or `-b`.
- Output goes to `workspace/output/<arch>/`, platform builds to
  `workspace/output/<arch>/platform/<platform>/` and host tools
  to `workspace/output/host/`.

| Short | Long          | Commands                              |
| ----- | ------------- | ------------------------------------- |
| `-c`  | `--cookbook`  | image, release, verify, shrink, flash |
| `-k`  | `--kernel`    | image, release                        |
| `-y`  | `--yes`       | flash, tidy, stop                     |
| `-n`  | `--no-verify` | flash                                 |
| `-r`  | `--reboot`    | frontend push                         |
| `-u`  | `--upstream`  | check-sources                         |
| `-f`  | `--failed`    | updates                               |
| `-e`  | `--except`    | cookbook make                         |
| `-o`  | `--only`      | cookbook platform                     |

### Recipes and builds

```sh
# which built package installs this file
./roux -p h700 owns /usr/lib/libz.so.1

# why a target needs a package (or @low-fat-mustard)
./roux why zlib toolchain

# run the last failed build again
./roux retry

# packages and files that changed between two images
./roux compare OLD.manifest.json NEW.manifest.json
```

- Packages > Recipes browses the recipes, and Create recipe adds a CMake,
  Meson, Autotools or Make package from a source archive.
- During a menu build, Tab picks a package, Enter follows its log and Esc
  goes back.
- `[options@<board>]`, `packages/patches/<pkg>/<board>` or
  `packages/files/<pkg>/<board>` tune a package for one device.
- Image builds leave manifests in `workspace/manifest` for `compare`, pruned
  after `ROUX_MANIFEST_DAYS` or past `ROUX_MANIFEST_KEEP` per image.

### Build settings

Change these under **Settings** in the menu, or with a command:

```sh
# every setting, in sections, with its current value
./roux settings

# save one, or go back to its default
./roux settings set ROUX_PARALLEL 6
./roux settings reset ROUX_PARALLEL
```

- They are saved in `config/local.conf`, for this computer only. You can edit
  it by hand, with one `NAME=value` on each line.
- `config/settings.conf` lists every setting, what it does and its default.
- An environment variable wins for one run.
- `ROUX_JOBS` uses half of the processor cores unless you set a number.

The ones that affect build speed most:

| Setting                   | Default | What it sets                          |
| ------------------------- | ------- | ------------------------------------- |
| `ROUX_PARALLEL`           | 4       | Packages built at once                |
| `ROUX_JOBS`               | half    | Compile jobs shared by those packages |
| `ROUX_IMAGE_PARALLEL`     | 3       | Device images built at once           |
| `ROUX_PRIORITY`           | low     | `normal` gives builds an equal share  |
| `ROUX_MEMORY_RESERVE_MIB` | a tenth | Memory left free for other programs   |
| `ROUX_DISK_RESERVE_GIB`   | 20      | Disk space left free                  |
| `ROUX_KEEP_BUILDS`        | no      | `yes` keeps finished build folders    |
| `ROUX_PAUSE_MINUTES`      | 10      | Longest wait for memory or disk space |
| `ROUX_MEMORY_PER_JOB_MIB` | 1536    | Memory allowed for each compile job   |
| `ROUX_CCACHE`             | auto    | `0` turns ccache off, `1` requires it |
| `ROUX_CCACHE_SIZE`        | 30G     | Size of the compiler cache            |
| `ROUX_LOG_HISTORY_LINES`  | 5000    | Lines kept in the live log view       |
| `ROUX_LOG_HISTORY_MIB`    | 4       | Text kept in the live log view        |
| `ROUX_LOG_READ_KIB`       | 128     | Size of each log read                 |
| `ROUX_MANIFEST_KEEP`      | 20      | Manifests kept per image              |
| `ROUX_MANIFEST_DAYS`      | 30      | Days a manifest is kept               |
| `ROUX_DISK_REPORT_DAYS`   | 3       | Days between disk checks              |

- Other programs go first while Roux builds. It cannot use the memory you keep
  free. When memory or disk space runs short, or other programs are kept waiting
  for the disk, Roux pauses until that clears. It stops work only when a long
  wait has not helped.
- Packages building together share one pool of compile jobs, so a big one uses
  the jobs others leave free.
- Stopping Roux also stops every program it started.
- Fewer jobs start when memory runs short, so raise
  `ROUX_MEMORY_PER_JOB_MIB` if a big package still runs out.

### Storage folders

Put these on your fastest disk, under **Storage folders** in the settings:

| Setting           | Default                   | What it holds                |
| ----------------- | ------------------------- | ---------------------------- |
| `ROUX_WORKSPACE`  | `workspace`               | Images, releases, QEMU disks |
| `ROUX_TEMP`       | `workspace/tmp`           | Temporary files from builds  |
| `ROUX_OUT_ROOT`   | `workspace/output`        | Toolchains and packages      |
| `ROUX_SOURCES`    | `workspace/sources`       | Downloaded source archives   |
| `ROUX_CCACHE_DIR` | `workspace/output/ccache` | Compiler cache               |

- An `output/` or `sources/` folder from an older checkout is still used where
  it is.
- `ROUX_OUT_ROOT` and `ROUX_TEMP` make the most difference to build times.
- The startup check says when these are on a hard drive, USB drive, network
  share or anything else slow, and names a faster drive if one is mounted.
- Roux never uses `/tmp`, and refuses a folder that is held in memory.
- Changing a setting leaves the existing files where they are.
- Move `sources` and the compiler cache yourself to keep using them. Built
  packages remember their folder, so a new `ROUX_OUT_ROOT` builds again.

## Boot and kernels

```sh
# devices with kernel and boot sources in boot/
./roux boot list

# kernel, device tree and bootloader into workspace/boot/
./roux boot build rg-vita-pro
./roux boot build all

# an image with the Roux kernel in place of the stock one
./roux image -k roux RG-VITA-PRO
```

- Allwinner devices get the device tree, boot package and boot image around
  the vendor kernel.
- Rockchip devices get the kernel from `packages/recipes/kernel/`, its modules
  and the vendor bootloader.
- Ingenic devices get the kernel with the device tree attached, and its
  `rootcheck` repairs the root partition before startup.
- [SCRATCH.md](docs/SCRATCH.md) walks through a build from nothing, kernel and
  userland included.

## Upkeep

```sh
# host, toolchains, repositories, cores, kits and boot sources
./roux health

# one device in detail
./roux device RG35XX-H

# where the space goes
./roux disk

# list finished build trees, then remove them
./roux tidy builds
./roux tidy builds --yes

# packages failing now (also recent and slow)
./roux history failed
```

## Base images

```sh
# devices and their parts
./roux base list

# unpack the parts into workspace/base-edit/rg35xx-h/, then pack the changes
./roux base unpack RG35XX-H
./roux base pack RG35XX-H

# a new device from its stock card or image
./roux base rip NEW-DEVICE /dev/sdX

# the same without the stock rootfs report
./roux base new NEW-DEVICE disk.img

# a 32 MiB BOOT FAT in place of the stock one
./roux base bootfs TUI-SMPRO-S 1 32 partitions

# rename a GPT partition
./roux base name RK-G350-V 2 rootfs
```

- `device/<device>/base/` holds `layout.json`, `loader.img.xz` and one
  `.img.xz` per partition.
- `rip` keeps the stock modules, firmware, vendor libraries, boot files and a
  report in `workspace/rip/<device>/`.
- MBR cards become GPT where the start of the card allows it, and stay MBR when
  the boot files name an MBR partition UUID.
- `bootfs` keeps the FAT's files and volume serial, drops the paths named after
  the size and moves the later partitions down.
- MustardOS names its partitions `rootfs` and `roms`, and leaves the names the
  bootloader looks up as the vendor set them.
- `device/common/userdata.img.xz` holds the userdata shared by every device,
  edited with `base unpack userdata` and `base pack userdata`.

### Trying a rootfs on a new device

```sh
./roux base probe stock.img
./roux base trial stock.img path/to/roux-rootfs trial.img
```

- System > Base images > Create a first-boot image with your rootfs does the
  same in the menu.
- Give the rootfs as a folder or an ext4 image built for the device's CPU, and
  add a partition number or name at the end to pick another partition.
- Works only on stock cards that boot straight from an ext4 partition, and
  other cards need `base rip`.
- Everything else on the card stays stock, userdata included.
- Rootfs has to fit the stock partition, with modules and firmware that suit
  the stock kernel.

## 32-bit libraries

```sh
# the 32-bit ARM toolchain, beside the aarch64 one
./roux -a armhf toolchain

# packages/sets/lib32.list for h700, into
# workspace/output/armhf/platform/h700/lib32.sqfs
./roux -a armhf -p h700 lib32
```

- PortMaster and other 32-bit ARM programs need these libraries, which the
  device mounts read only at `/usr/lib32`.
- `PLATFORM_LIB32` in `device/platform/` picks the platforms that get the pack.
- Packs hold the libraries in the set, the 32-bit SDL2 video driver and any
  vendor 32-bit GPU libraries.

## Testing frontend changes

```sh
# build only, into ../frontend/bin
./roux -p h700 frontend

# build, copy onto the device and restart the frontend
./roux -p h700 frontend push root@192.168.0.10

# the same, rebooting so the daemons restart too
./roux -p h700 frontend push -r

# the same over ADB, where adb:SERIAL picks one device
./roux -p a523 frontend push adb

# compile_commands.json for an editor, and a formatting check
./roux frontend database
./roux frontend format --check
```

- Builds the frontend from `../frontend`.
- `./roux devices` lists each device's platform for `-p`.
- Set `ROUX_PUSH_HOST=root@192.168.0.10`, or `adb`, in `config/local.conf` to
  leave the address out.
- First push backs up the device's frontend to primary storage in case
  something stuffs up.

## Emulation

```sh
# x86_64 kernel, rootfs and QEMU disks into workspace/emulation/mustardos
./roux emulate build

# start it in a QEMU window, or pick another cookbook
./roux emulate run
./roux emulate run low-fat-mustard

# a blank ROMS disk, as on a freshly flashed card
./roux emulate reset
```

- Runs MustardOS as the `qemu-x86_64` device on this PC, for testing
  without a handheld.
- Needs `qemu-system-x86_64` from the distribution. Without it, the menu has
  no Emulation section.
- Uses KVM when `/dev/kvm` is usable, and slower CPU emulation otherwise.
- Rebuilding keeps the ROMS disk, and `reset` replaces it.
- SSH, the web dashboard and SFTP listen on 127.0.0.1, at ports 2222,
  8080 and 2022.
- The `ROUX_QEMU_*` settings in `config/local.conf`, or Emulation settings in
  the menu, change the ports, processors, memory and disk size.
- The guest console goes to `workspace/emulation/COOKBOOK/console.log`.

## Optional packages

```sh
# workspace/output/aarch64/platform/h700/packages/my-tool-h700.tar.gz
./roux -p h700 package my-tool

# on the device, as root
tar -xzf my-tool-h700.tar.gz -C /
```

- Recipes in `packages/recipes/custom/` add a package, or replace the built-in
  recipe with the same name.
- Archives carry the runtime libraries the package needs.

## Cookbooks

```sh
# packages/cookbooks/gb-only.list with one core, or everything but the cores
./roux cookbook make gb-only libretro-gambatte
./roux cookbook make no-cores -e 'libretro-*'

# an image from it
./roux image -c gb-only RG35XX-H

# another Game Boy core on one platform, then back again
./roux cookbook platform gb-only jz4770 -libretro-gambatte libretro-tgbdual
./roux cookbook platform gb-only jz4770 --reset

# what each cookbook holds
./roux cookbook list
./roux cookbook show gb-only
```

- Cookbooks pick the emulators, applications and cores an image carries.
- `mustardos` carries everything, like an everything bagel.
- Dependencies come along too, such as zulu for the libretro-freej2me core.
- Images take the cookbook's name, such as
  `Low-Fat-Mustard_RG35XX-H_<version>_<codename>.img`, and `verify`, `shrink`
  and `flash` take the same `-c` to find them.
- Cookbooks menu ticks packages for every platform or one, and image builds
  ask which cookbook to use.
- `./roux cookbook remove NAME` deletes a cookbook and its folder.

### The cookbook file

`packages/cookbooks/<name>.list` lists packages first, then optional sections:

- `-name` lines leave a package out of what a `@set` brings in.
- `[packages@jz4770]` changes the packages for one platform, where a name adds a
  package and `-name` leaves it out.
- `[image]` can set `lib32 = no`, `libpack = no`, `rootfs_size = MiB` and
  `rootfs_min_free = MiB`, with a suffix such as `rootfs_size_h700` for one
  platform only.
- `[capability]` turns features off, as listed below.
- `[prune]` lists paths to take out of the image.
- `[link]` points a link somewhere else, as `PATH = TARGET` with a target
  relative to the link.
- `[init]` lists paths in `init/` to leave out of the first user data, such as
  unused BIOS folders.
- Folders named after a cookbook, such as `packages/cookbooks/low-fat-mustard/`,
  hold files copied over the image root after `[prune]` and `[link]`.
- `init@jz4770/` inside that folder adds first user files for one platform,
  such as `init@jz4770/MUOS/pickles/settings/core/gpsp.ini`.

### Capabilities

Set any of these to `no` under `[capability]`, such as `network = no`, to turn
a feature off and hide its options:

- `network`, `bluetooth`, `hdmi`, `portmaster`, `theme`, `application`,
  `external`, `retroarch` and `pipewire` turn off those features.
- `device` hides the Device Capabilities screen in Device Details.
- `catalogue` hides Catalogue Sets.
- `wallpaper` turns off video wallpapers and background scaling.
- `background_play` stops Wasabi playing after it closes.
- `extra_cores` shows every core and hides Additional Cores.
- `hook` turns user hook scripts off.
- `chime` stops the startup chime.
- `colour_filter`, `shader` and `overlay` turn those effects off in Pickles,
  Wasabi and Chutney, and `colour_filter` covers brightness, contrast,
  saturation, hue and gamma too.
- `extra_processing` turns off effects that cost time on every frame, such as
  run-ahead, the visualiser and page transitions.
- `udev` runs no udev daemon, so devices plugged in later that need a driver or
  a udev rule won't work.
- `onscreen` hides the clock, battery, FPS, playtime, page number, read time,
  speed and pause indicators and the seek timeline.
- `notification` hides pop-up messages, achievement unlocks included.
- `level_bar` hides the volume and brightness bars, and the levels still
  change as normal.
- `loading` hides loading and start-up messages.
- `power_effect` turns off the CRT power on, power off and degauss animations.
- `layout` hides the main menu and content layout options and the Layout and
  Grid Mode settings, and ignores saved layouts, so the theme's layout is
  always used.
- `colour` hides the custom colour options and ignores saved colours and folder
  colour schemes.

Roux writes the cookbook name to `config/system/cookbook` in the image, and
the Cookbook section of Device Details shows it next to how many features in
each group are off.

### Low Fat Mustard

Read `packages/cookbooks/low-fat-mustard.list` for a complete example:

- Pickles as the only emulator, with the plain No Frills theme.
- JZ4770 devices use Snes9x 2005, gpSP and PCSX ReARMed with settings tuned for
  a single core.
- muSudoku, 2048 Plus and vTree Gold, plus the built-in Archive Manager,
  Terminal and Task Toolkit.
- No networking, Bluetooth, HDMI, PortMaster, themes, PipeWire, udev, 32-bit
  libraries or on-screen effects.
- Fixed menu and content layouts, with custom colours still available.
- 1024 MiB rootfs, or 1152 MiB on A523 devices, keeping 256 MiB free.
- Build it with `./roux image -c low-fat-mustard RG35XX-H`.

## Libretro cores

- Core recipes go in `packages/recipes/libretro/<core>/`, manifests in
  `packages/files/libretro/<core>/` and patches in
  `packages/patches/libretro/<core>/`.
- Releases check the core recipes before building images.
- `packages/recipes/libretro/README.md` explains how to add one.

## Staying up to date

- Checks for a newer Roux at most once an hour, set by
  `ROUX_SELF_UPDATE_MINUTES`, then updates, says what changed and starts again.
- Skips the update when your checkout has local commits or clashing changes,
  or another Roux is running.
- Set `ROUX_SELF_UPDATE=no` in `config/local.conf` to turn this off.
- Brings the repositories in `config/repos.list` up to date on the same
  schedule, but leaves any with uncommitted changes or local commits alone.
- Set `ROUX_REPO_UPDATE=no` to leave them alone.
- Opening the menu runs a startup check, logged in `workspace/log/roux`, that
  lists missing host programs, offline source hosts, sources to download and
  package updates.
- Set `ROUX_STARTUP_CHECK=no` to go straight to the menu.

## Moving the builder

```sh
# after moving the checkout
./roux relocate

# from an older checkout
./roux relocate /old/path/roux
```

- Host and toolchain trees move to `before-relocate-*` and rebuild as needed.

## Layout

| Folder       | What it holds                                      |
| ------------ | -------------------------------------------------- |
| `device/`    | One folder per device, with everything about it    |
| `packages/`  | Recipes, patches, and the lists that pick packages |
| `config/`    | Settings, the release name and processor types     |
| `lib/`       | The code behind `./roux`, see `lib/README.md`      |
| `docs/`      | Longer guides and pictures                         |
| `workspace/` | Everything Roux downloads, builds and writes       |

In `packages/`:

- `recipes/<group>/` holds one `.roux` recipe per package, with settings and
  then `[options]`, `[configure]`, `[build]` and `[install]` sections.
- `patches/<package>/` holds patches, with `<arch>/` and `<platform>/` folders
  for one architecture or platform.
- `files/<package>/` holds a recipe's support files.
- `sets/<name>.list` lists the packages in a rootfs or overlay.
- `cookbooks/<name>.list` lists what goes in an image.

`config/backgrounds.list` names the backgrounds shrunk to each device's
screen, and the zoom each needs, so they load fast.

## Sources

```sh
# check source hosts, cached sources and downloads
./roux check-sources

# download every source and compare it with its recipe
./roux check-sources -u

# record content hashes after changing a recipe's source
./roux sources-index

# files for a mirror, and every source for an offline build
./roux mirror
./roux fetch-all
```

- Recipes pin a version and a SHA256 of the downloaded archive.
- Sources come from `workspace/sources/`, the `ROUX_MIRROR` mirror,
  then upstream.
- Source URLs and mirrors must use https.
- `{version}` in a URL or file name expands to the release, and
  `{version_underscore}` and `{version_compact}` turn `1.92.0` into `1_92_0`
  and `1920`.
- Prefer a release file the project uploads, or pin the tag's commit with
  `commit = HASH` and `{commit}` in the URL, since tags can move.
- Downloads with different bytes still pass if their files match the hashes
  in `packages/sources.tree`.
- Add the old `SOURCE=`, `FILE=` and `SHA256=` lines to
  `packages/moves.list` after a source only moves, so nothing rebuilds.
- `./roux bump` changes a recipe's version, commit and sha256 together.

## Licence

- Licensed under the GNU General Public License v3.0, in `LICENSE`.
- Packages Roux builds keep their own licences, and patches in
  `packages/patches/` keep their authors' licences.
- `packages/files/vendor/`, `device/<device>/boot/` and `device/<device>/base/`
  hold vendor parts from each device's stock firmware, such as GPU drivers,
  bootloaders and kernels, which belong to their makers.
