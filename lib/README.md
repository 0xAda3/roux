# The code behind `./roux`

`roux` in the folder above reads the settings and runs a command. The work is
done by the files here, one folder for each job:

| Folder     | What it does                                          |
| ---------- | ----------------------------------------------------- |
| `core/`    | Settings, shared functions, reports and updating Roux |
| `host/`    | Checks this computer, its programs and its disks      |
| `run/`     | One Roux at a time: watching, stopping and pausing    |
| `menu/`    | Menus, the live build view and icons                  |
| `build/`   | Recipes, sources, package builds, sets and cookbooks  |
| `device/`  | Device settings, frontend push and emulation          |
| `image/`   | Base kits, boot parts, images and flashing            |
| `release/` | Fills, stamps, verifies and compresses each image     |
| `tools/`   | Extras to run by hand                                 |

## Finding your way

- Start from the command at the end of `roux`. It names the function to look
  for, such as `ROUX_FLASH` in `image/flash.sh`.
- `.sh` files are loaded by `roux` and hold functions starting with `ROUX_`, or
  `UI_` for the menus. Loading one runs nothing.
- `.py` files are programs those functions run, for work that is awkward
  in shell.
- `release/` scripts run on their own, one for each step of an image.

## Making a change

- Put new code in the folder for its job. A new `.sh` file also needs a line at
  the top of `roux`.
- `host/host.list` names the programs Roux needs from the computer.
- Write to `$TMPDIR`, never `/tmp`, and give every new setting a line
  in `config/settings.conf`.
- Run `./roux check-settings`, `./roux check-devices` and
  `./roux check-cores` afterwards.
