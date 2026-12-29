# MSI RGB Control

Graphical Linux tool for controlling RGB lighting on MSI laptops that use the SteelSeries KLC controller (`1038:1122`). The GUI is in English. It is built with PySide6 / Qt 6 and runs on both Wayland and X11.

You can colour each key individually, set brightness per key, control the lid logo and the front light bar, save favourites, and apply built-in profiles — without `sudo` once the udev rule is in place.

![Per-key tab](docs/screenshots/per-key.png)

*Tab 1, **Per Key**: interactive MSI Stealth keyboard map, paint mode, group selection, per-key brightness, and a live per-key readout.*

![Logo, light bar, and profiles tab](docs/screenshots/logo-lightbar-profiles.png)

*Tab 2, **Logo, Light Bar & Profiles**: separate logo and light-bar colours, the LED mapper, and all 19 built-in presets.*

![Favorites tab](docs/screenshots/favorites.png)

*Tab 3, **Favorites**: save and restore complete layouts, including per-key colours, logo, light bar, and brightness.*

## Introduction

MSI RGB Control keeps the keyboard, lid logo, front light bar, and power button (`⏻`) in one shared state. Changes are sent as targeted HID writes to the controller, so you can adjust one zone without overwriting the others.

On startup the app loads the last saved state from `~/.config/msi-rgb-control/` and shows whether the controller is reachable. The top bar has global brightness (0–100 %), the **Apply immediately** checkbox, **Send all**, and **All off**. Three tabs cover everyday use:

1. **Per Key** — click, drag, or paint on the keyboard map.
2. **Logo, Light Bar & Profiles** — chassis lighting and ready-made presets.
3. **Favorites** — save and restore complete layouts.

This project is unofficial and is not affiliated with MSI or SteelSeries.

## Features

- **Per-key RGB and per-key brightness (0–100 %).** Every physical key has its own colour and its own brightness. Global brightness then scales the whole layout on top of that.
- **Keyboard layout picker.** The preview can show English US, Swedish, Swedish without dead keys, Norwegian, Danish, Finnish, German, or UK legends. Auto-detect reads KDE `kxkbrc`, then `localectl`, then `setxkbmap`. Only the printed labels change; the physical keys and LED codes stay the same. The choice is saved in `state.json`.
- **Exact MSI Stealth layout.** The map follows the selected legend layout on the same physical key positions, including the function row, numeric keypad, arrow keys, Copilot key, and power button. Down sits under Up, Right sits under numpad 1, and numpad 0 sits under numpad 2. The top row from Esc through the power key is shorter than the other rows and spans the keyboard width. `⏻` is linked directly to the logo/light bar: until the power button has its own mapped LED codes, it follows the chassis lighting.
- **Paint mode.** Turn on paint mode and click or drag to paint with the selected colour and brightness. With paint mode off, select keys (click, Ctrl+click, or drag) and use **Color selected**, **Turn selected off**, or **Color all**.
- **Quick-select groups.** The buttons **All**, **WASD**, **Arrows**, **F-row**, **Number row**, **Letters**, **Modifiers**, **Numpad**, and **Clear**.
- **Favorites.** Save the complete state — per-key colours, per-key brightness, logo, light bar, power button, and global brightness — to `~/.config/msi-rgb-control/favorites.json`.
- **Separate logo and light-bar controls.** Dedicated colour pickers for the logo on the back of the lid and the light bar along the front edge. A built-in LED mapper uses binary search (about 7 clicks) plus manual hex entry to find which KLC codes belong to the logo, light bar, and power button. The map is stored in `led_map.json`.
- **All 19 built-in presets.**
  - 11 `msi-lightbar` profiles: Night, Amber, Glow (with light bar), Red, Christmas, Matrix, Ocean, Lava, Synthwave, Grape, and Rainbow. They fill every key in the shared state.
  - 8 `msi-perkeyrgb` SteelSeries hardware presets: Default, Aqua, Chakra, Disco, Drain, Freeway, Rainbow split, and Roulette. They send the keyboard’s built-in modes straight to the controller.
- **Live animated keyboard preview for hardware presets.** When a SteelSeries preset is active, Tab 1 shows a smooth live preview of that animation on the keyboard map. The preview is decoded from the real HID preset packets, so each key follows its own effect slot, colour stops, wave timing, and static/off assignment. Default’s wave starts at the centre and travels outward. Rainbow split’s preview travels outward from the centre to both sides. Animated previews follow the packet tick timing (10 ms per tick); Disco runs at half that packet clock, and Aqua runs slightly slower than the 10 ms tick. Drain previews, and applies, its wave on every key. Hover or select a key to read what it is set to do in the readout under the keyboard. Colouring, painting, or turning off individual keys while a preset is active overrides only those keys; the others keep animating, and the readout says whether a key follows the preset or has its own override. The firmware keeps running the effect on the laptop. The 11 `msi-lightbar` profiles, including Rainbow, stay static on both the hardware and the preview.
- **Per-key inspector.** Under the keyboard map, a compact readout updates as you hover or select a key. The readout keeps a fixed height of three text lines, so the layout does not shift when the text wraps. Longer text is shortened in that area. Keys in the preview do not show a separate hover tooltip. In static mode it shows the key’s colour, per-key brightness, and global brightness. `⏻` reports whether it is linked to the logo / light bar or mapped to its own KLC codes.
- **Wayland and X11 support.** Qt 6 / PySide6 with the Fusion style. The window opens large enough for the content (at least about 1120×875) and scrolls if the screen is smaller.
- **Unified state and targeted `0x0e` matrix writes.** Everything is stored under `~/.config/msi-rgb-control/` (`state.json`, `favorites.json`, `led_map.json`). Writes use packet sizes that avoid the firmware region IDs `0x0b`, `0x18`, `0x24`, and `0x2a`, so changing the logo or light bar does not overwrite the keyboard, and a key change sends only the keys that changed.

## Hardware requirements

- MSI laptop with the SteelSeries KLC USB HID controller **`1038:1122`**.
- Tested on **MSI Stealth A18 AI+ A3HWHG** running **CachyOS** with **KDE Plasma 6** on **Wayland**.
- Linux with `hidraw` support. Confirm the device appears in `lsusb` as `1038:1122`.

Other MSI models with the same USB ID may work, but the keyboard map and LED codes are built for the MSI Stealth. Run the LED mapper on the machine you actually use. A different controller ID can be selected; see [Using a different controller / USB ID](#using-a-different-controller--usb-id).

## Installation guide

### Step 1: Grant write access without `sudo` (udev rule)

By default only root can write to `/dev/hidraw*`. Copy the included rule and reload udev:

```bash
sudo cp udev/99-msi-rgb-control.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

If the controller was already connected, unplug and reconnect it, or log out and back in so the active session receives `uaccess`. After that a normal user can open the HID node without `sudo`. The app shows **Controller 1038:1122 ready** when permissions are correct.

If you use a different controller ID, edit `idVendor` and `idProduct` in the rule to match that device before reloading udev. The rule in `udev/99-msi-rgb-control.rules` is:

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1038", ATTRS{idProduct}=="1122", MODE="0660", TAG+="uaccess"
```

`TAG+="uaccess"` grants access to the logged-in user on distributions that use systemd-logind (for example CachyOS, Fedora, and most modern desktops). If your distribution does not use `uaccess`, use one of these alternatives:

```
# World-writable access for local users (simpler, less strict):
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1038", ATTRS{idProduct}=="1122", MODE="0666"

# Or restrict access to the plugdev group (add your user to the group afterwards):
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1038", ATTRS{idProduct}=="1122", MODE="0660", GROUP="plugdev"
```

Reload udev the same way after changing the rule. With `GROUP="plugdev"`:

```bash
sudo usermod -aG plugdev "$USER"
```

Then log out and back in.

### Step 2A: Run a prebuilt AppImage

Download `MSI-RGB-Control.AppImage` from the [GitHub Releases](https://github.com/Tall3/msi-rgb-control/releases) page, then:

```bash
chmod +x MSI-RGB-Control.AppImage
./MSI-RGB-Control.AppImage
```

AppImage needs FUSE 2. On Debian/Ubuntu the package is `libfuse2`. On Arch/CachyOS it is `fuse2`. If FUSE is missing, or the AppImage refuses to start, run:

```bash
./MSI-RGB-Control.AppImage --appimage-extract-and-run
```

Application-menu shortcut for KDE Plasma and other desktops that read `.desktop` files. Replace the path with the directory that holds the AppImage:

```bash
mkdir -p ~/.local/share/applications
cat > ~/.local/share/applications/msi-rgb-control.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=MSI RGB Control
Comment=Control RGB lighting on the MSI laptop
Exec=/path/to/MSI-RGB-Control.AppImage
Icon=msi-rgb-control
Terminal=false
Categories=Settings;HardwareSettings;
EOF
```

On KDE you can also right-click the AppImage and add it to the application menu. The icon file `msi-rgb-control.svg` is in the source tree if you want `Icon=` to point at an absolute path.

### Step 2B: Build the AppImage yourself from source

Clone the repository and run the build script:

```bash
git clone https://github.com/Tall3/msi-rgb-control.git
cd msi-rgb-control
chmod +x build-appimage.sh
./build-appimage.sh
```

The build needs:

- **Python 3**
- **hidapi** (`libhidapi-hidraw`), so the library can be bundled into the AppImage
- **fuse2** / `libfuse2`, both to run AppImages and for `appimagetool`
- a virtual environment in `.venv` with PyInstaller and PySide6, because the script calls `.venv/bin/python`
- `tools/appimagetool` (the `tools/` directory is gitignored and is not part of this repository)

Example setup:

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install pyinstaller PySide6
mkdir -p tools
# Download appimagetool for x86_64 and save it as tools/appimagetool
chmod +x tools/appimagetool
./build-appimage.sh
```

The result is `MSI-RGB-Control.AppImage` in the project root. Start it as in step 2A.

You can also run the source tree directly, with the same udev rule:

```bash
python3 -m venv .venv
.venv/bin/pip install PySide6
# Install hidapi from your distribution (for example hidapi / libhidapi-hidraw)
.venv/bin/python main.py
```

`python3 main.py --dry-run` starts the GUI without writing to the hardware. `python3 main.py --self-test` dry-runs key, logo, light-bar, and preset writes, and checks the live hardware-preset preview and per-key readout. `python3 main.py --version` prints `MSI RGB Control 2.13`. `python3 main.py --usb-id 1038:1122` selects the controller for that run.

## Using a different controller / USB ID

The default controller is the SteelSeries KLC device **`1038:1122`**. Existing setups keep that ID. Old `state.json` files without a `usb_id` field still load.

A different USB ID may use a different protocol or LED map. Only KLC-compatible controllers will work. Older MSI keyboards, for example MSI/SteelSeries Engine boards that enumerate as **`1770:ff00`**, use a different protocol and are not supported.

Find the ID:

```bash
lsusb
# Look for a SteelSeries entry, vendor 1038, for example:
# Bus 003 Device 005: ID 1038:1122 SteelSeries ApS ...

# Or list the hidraw nodes and read each uevent:
ls /sys/class/hidraw/*/device/uevent
grep -H -e HID_ID -e HID_NAME /sys/class/hidraw/hidraw*/device/uevent
# HID_ID looks like 0003:00001038:00001122
# HID_NAME is the product name
```

Set the ID, with this precedence: `--usb-id`, then `MSI_RGB_USB_ID`, then the saved `usb_id` in `~/.config/msi-rgb-control/state.json`, then the default `1038:1122`.

- GUI: click **Controller…**, pick a detected SteelSeries device or type `VVVV:PPPP`, then **Save and reconnect**. The status badge shows the active ID.
- CLI: `./MSI-RGB-Control.AppImage --usb-id 1038:1122`
- Environment: `MSI_RGB_USB_ID=1038:1122 ./MSI-RGB-Control.AppImage`

The udev rule must use the same vendor and product. Replace the placeholders, install the rule, reload udev, then replug the controller or log out and back in:

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="VVVV", ATTRS{idProduct}=="PPPP", MODE="0660", TAG+="uaccess"
```

```bash
sudo cp udev/99-msi-rgb-control.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

The per-key layout and LED codes are built for the MSI Stealth. After changing the controller, run the LED mapper for the logo, light bar, and power button.

## Credits & licenses

MSI RGB Control builds on earlier Linux work for MSI keyboards. Thanks to:

- **Askannz (Robin Lange)** for [msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb) (MIT). The HID layer, key codes, and SteelSeries hardware presets come from that project. The license is preserved in [`vendor/LICENSE.msi-perkeyrgb`](vendor/LICENSE.msi-perkeyrgb).
- **fenyx** for **[msi-lightbar-linux](https://github.com/fenyxsomnia/msi-lightbar-linux)** (MIT). The `0x0e` matrix protocol, profiles, and logo/light-bar handling come from that project. The license is preserved in [`vendor/LICENSE.msi-lightbar`](vendor/LICENSE.msi-lightbar).
- **Gibtnix** and contributors for [MSIKLM](https://github.com/Gibtnix/MSIKLM) (GPL-3.0), who pioneered Linux MSI keyboard RGB control and inspired the ecosystem this project builds upon.
- **PySide6 / Qt 6** (LGPL-3.0) for the graphical interface, and **hidapi** for talking to the HID controller.
- **Grok**

This GUI project itself is licensed under the **MIT License**. See [`LICENSE`](LICENSE).

The source under `vendor/` keeps each upstream license. Keep those files if you redistribute the project.
