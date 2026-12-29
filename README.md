# MSI RGB Control

MSI RGB Control is a Linux application that controls the RGB lights on MSI laptops with a SteelSeries KLC controller. The default controller ID is `1038:1122`. The application shows its user interface in English. The application uses PySide6 / Qt 6 and operates on Wayland and X11. This repository contains version **2.14**.

You can set a different color and brightness for each key. You can also control the logo on the lid and the front light bar. The application saves favorites and applies preset configurations. It is not necessary to use `sudo` after you install the udev rule. If your laptop has a different KLC-compatible ID, you can set the application to that ID.

![Per-key tab](docs/screenshots/per-key.png)

*Tab 1, **Per Key**: This tab shows a map of the MSI Stealth keyboard. You can paint keys, select groups of keys, and set the brightness of each key. The tab also shows the settings of the key that you select.*

![Logo, light bar, and profiles tab](docs/screenshots/logo-lightbar-profiles.png)

*Tab 2, **Logo, Light Bar & Profiles**: This tab has controls for the colors of the logo and the light bar. It also contains the LED mapper and all 19 presets.*

![Favorites tab](docs/screenshots/favorites.png)

*Tab 3, **Favorites**: This tab saves complete layouts and loads them again. Each layout includes the colors of the keys, the logo, the light bar, and the brightness.*

## Introduction

MSI RGB Control keeps one set of data for the keyboard, the lid logo, the front light bar, and the power button (`⏻`). The application sends Human Interface Device (HID) data only to the specified lights. Thus, you can change one area and the other areas stay the same.

When the application starts, it loads the last saved data from `~/.config/msi-rgb-control/`. It also shows if it can connect to the controller. The top bar shows the active controller ID and the global brightness (0–100 %). It also shows these controls: **Apply immediately**, **Send all**, **All off**, and **Controller…**.

The application has three tabs:

1. **Per Key**: Click a key, drag across keys, or paint keys on the keyboard map.
2. **Logo, Light Bar & Profiles**: Control the lights on the laptop body and apply presets.
3. **Favorites**: Save complete layouts and load them again.

This project is not an official MSI or SteelSeries product. MSI and SteelSeries have no connection to this project.

## Features

### Keyboard colors and layout

- **Color and brightness of each key (0–100 %).** You can set a color and a brightness for each physical key. The global brightness then increases or decreases the brightness of the full layout.
- **Selection of the keyboard layout.** The keyboard map can show labels for these layouts:
  - English US
  - Swedish
  - Swedish without dead keys
  - Norwegian
  - Danish
  - Finnish
  - German
  - UK

  The automatic selection of the layout first reads KDE `kxkbrc`. If this does not give a layout, it tries `localectl` and then `setxkbmap`. The selected layout changes only the labels that the application shows. The physical keys and the LED codes stay the same. The application saves your selection in `state.json`.
- **MSI Stealth keyboard layout.** The map shows the selected labels at the same physical key positions. It includes these keys:
  - Function keys
  - Numeric keypad
  - Arrow keys
  - Copilot key
  - Power button

  The Down arrow is below the Up arrow. The Right arrow is below the 1 key of the numeric keypad. The 0 key of the numeric keypad is below its 2 key.

  The top row starts at Esc and ends at the power button. This row is shorter than the other rows and extends across the full width of the keyboard.
- **Power button.** If the power button (`⏻`) has no LED codes of its own, it uses the lights of the laptop body. You can use the LED mapper to give the power button its own LED codes.

### Selection and paint mode

- **Paint mode.** Use this mode to paint keys immediately:
  1. Select the **Paint mode (click/drag to paint immediately)** checkbox.
  2. Click a key, or drag across keys, to apply the selected color and brightness.

  To change a group of selected keys, do these steps:
  1. Clear the **Paint mode (click/drag to paint immediately)** checkbox.
  2. Select the keys with a click, Ctrl+click, or a drag.
  3. Click **Color selected**, **Turn selected off**, or **Color all**.
- **Buttons for groups of keys.** The application has these buttons to select groups of keys: **All**, **WASD**, **Arrows**, **F-row**, **Number row**, **Letters**, **Modifiers**, **Numpad**, and **Clear**.
- **Favorites.** The application saves the complete configuration in `~/.config/msi-rgb-control/favorites.json`. This configuration includes the color and brightness of each key. It also includes the logo, the light bar, the power button, and the global brightness.

### Logo, light bar, and presets

- **Controls for the logo and the light bar.** You can select a color for the logo on the rear of the lid. You can select a different color for the light bar on the front edge. The LED mapper finds the KLC codes for the logo, the light bar, and the power button. It uses a binary search, which usually needs approximately seven clicks. You can also enter the codes manually as hexadecimal values. The application saves the map in `led_map.json`.
- **19 presets.** The application includes 11 profiles from `msi-lightbar`:
  - Night
  - Amber
  - Glow (with light bar)
  - Red
  - Christmas
  - Matrix
  - Ocean
  - Lava
  - Synthwave
  - Grape
  - Rainbow

  These profiles set the colors of all keys in the saved configuration.

  The application also includes 8 SteelSeries hardware presets from `msi-perkeyrgb`:
  - Default
  - Aqua
  - Chakra
  - Disco
  - Drain
  - Freeway
  - Rainbow split
  - Roulette

  These presets send the internal modes of the keyboard directly to the controller.
- **Animated preview of hardware presets.** When a SteelSeries preset is active, **Per Key** shows an animation on the keyboard map. The application calculates this preview from the same HID data that it sends to the controller. For each key, the preview uses the effect, colors, and times from that data. The preview also shows which keys have a constant color or are off.

  The Default wave starts at the center and moves to the edges. The Rainbow split preview also moves from the center to the two sides. The Drain preview and the Drain hardware effect apply the wave to all keys.

  The preview usually uses the timing from the HID data, which is 10 ms for each step. The Disco preview operates at half this speed. The Aqua preview is a little slower than 10 ms for each step.

  The Disco preview gives each key a random color. The application selects these random colors when it starts. The colors stay the same until you close the application. These colors do not change the hardware preset.

  If you change the color of a key, or deactivate a key, only that key changes. The other keys continue to show the animation. The keyboard firmware continues the effect on the laptop. The 11 `msi-lightbar` profiles do not move on the laptop or in the preview. The Rainbow profile is also one of these 11 profiles.

### Key information, controller, and saved data

- **Key information.** The application shows information about a key below the keyboard map. Move the mouse pointer onto a key, or select a key, to see this information. If no hardware preset is active, the information shows the color and brightness of the key. It also shows the global brightness. If a hardware preset is active, the information shows if the key uses the preset or its own settings. For `⏻`, it shows if the power button uses the logo and light bar or its own KLC codes.

  The area for this information always has the height of three lines of text. Thus, the layout does not move when the text changes. The application makes long text shorter to fit this area. The keys on the keyboard map do not show a tooltip when you put the mouse pointer on them.
- **Controller ID.** The default ID is `1038:1122`. **Controller…** shows the SteelSeries devices that the application finds. It can also show all hidraw devices. You can select a device from the list or enter an ID as `VVVV:PPPP`. The application saves your selection in `state.json` and shows the active ID in the status area. A command-line option or an environment variable can specify a different ID for one start of the application.
- **Wayland and X11.** The application uses Qt 6 / PySide6 with the Fusion style. The initial window has sufficient space for its contents. Its size is usually 1120×875 pixels or more. If the screen is smaller, you can scroll the contents.
- **Saved data and controlled HID data.** The application saves all data in `~/.config/msi-rgb-control/`. This directory contains `state.json`, `favorites.json`, and `led_map.json`. The application sends `0x0e` matrix data to the controller. It uses packet sizes that are different from the firmware region IDs `0x0b`, `0x18`, `0x24`, and `0x2a`. Thus, a change to the logo or the light bar does not change the keyboard. When you change keys, the application sends only the keys that changed.

## Hardware requirements

- Use an MSI laptop with a SteelSeries KLC USB HID controller. The usual ID is **`1038:1122`**. You can use a different KLC-compatible ID. Refer to [Quick setup on your laptop](#quick-setup-on-your-laptop).
- The developer tested the application on an **MSI Stealth A18 AI+ A3HWHG**. This laptop used **CachyOS** with **KDE Plasma 6** on **Wayland**.
- Use Linux with `hidraw` support.

The keyboard map and the LED codes are for the MSI Stealth. The application can possibly operate with other MSI models that have a KLC controller. Use the LED mapper on the laptop that you use. A different USB ID can use a different protocol or LED map.

**CAUTION:** Use only KLC-compatible controllers. The application does not operate with other controllers. Older MSI/SteelSeries Engine devices, for example **`1770:ff00`**, use a different protocol.

## Installation guide

### Quick setup on your laptop

Do these steps in the specified sequence. It is not necessary to clone the repository to use the AppImage from GitHub Releases.

Some commands below use the syntax of the bash shell. To use that shell, start `bash` in your terminal.

#### Step 1: Find your USB ID

1. Enter this command to find the USB ID:

   ```bash
   lsusb | grep -i steelseries
   ```

Example output:

```
Bus 001 Device 003: ID 1038:1122 SteelSeries ApS SteelSeries KLC
```

2. Write down the vendor ID and the product ID.

In `1038:1122`, **`1038` is the vendor ID** and **`1122` is the product ID**. If your output shows different IDs, use those IDs in the next steps.

If the `lsusb` command is not available, do these steps:

1. Install the `usbutils` package.
2. Enter the command again.

You can also read the data for the hidraw devices:

```bash
ls /sys/class/hidraw/*/device/uevent
grep -H -e HID_ID -e HID_NAME /sys/class/hidraw/hidraw*/device/uevent
```

An example of `HID_ID` is `0003:00001038:00001122`. The field after the first colon contains the vendor ID. The last field contains the product ID. `HID_NAME` is the product name.

#### Step 2: Create the udev rule with your ID

If you do not install a udev rule, only the root user can write to `/dev/hidraw*`. This rule lets your user account open the controller.

1. In the commands below, replace `1038` and `1122` with the vendor ID and the product ID from step 1. If your IDs are the same, keep the values.
2. Enter the commands:

   ```bash
   VENDOR=1038
   PRODUCT=1122
   echo "SUBSYSTEM==\"hidraw\", ATTRS{idVendor}==\"$VENDOR\", ATTRS{idProduct}==\"$PRODUCT\", MODE=\"0660\", TAG+=\"uaccess\"" | sudo tee /etc/udev/rules.d/99-msi-rgb-control.rules
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

3. If you can disconnect the controller, do these steps to apply the permission:

   1. Disconnect the external controller.
   2. Connect the external controller again.

4. If you cannot disconnect the controller, do these steps to apply the permission:

   1. End your user session.
   2. Start a new user session.

This gives your session the `uaccess` permission. Then you can open the HID device without `sudo`.

`TAG+="uaccess"` operates on distributions that use systemd-logind. Examples are CachyOS and Fedora. For other permission options, refer to [Other udev permission options](#other-udev-permission-options).

#### Step 3: Download and start the AppImage

1. Download `MSI-RGB-Control.AppImage` from the [GitHub Releases](https://github.com/Tall3/msi-rgb-control/releases) page.
2. Open a terminal in the directory that contains the file.
3. Enter these commands to make the file executable and start the application:

   ```bash
   chmod +x MSI-RGB-Control.AppImage
   ./MSI-RGB-Control.AppImage
   ```

The AppImage needs FUSE 2. On Debian and Ubuntu, the package name is `libfuse2`. On Arch and CachyOS, the package name is `fuse2`.

If FUSE is not available, or the AppImage does not start, enter this command:

```bash
./MSI-RGB-Control.AppImage --appimage-extract-and-run
```

#### Step 4: Set a controller ID that is different from `1038:1122`

The default ID is `1038:1122`. If step 1 showed this ID, go to step 5.

If your ID is different, make sure that the udev rule from step 2 uses the same ID. Use only one of these methods to set the ID in the application.

To save the ID in the application:

1. Click **Controller…**.
2. Select the device from the list, or enter your ID in the format `VVVV:PPPP`.
3. Click **Save and reconnect**.

The application saves the ID in `~/.config/msi-rgb-control/state.json`.

To use a different ID for one start, do these steps:

1. Replace `VVVV:PPPP` in this command with your ID.
2. Enter the command:

   ```bash
   ./MSI-RGB-Control.AppImage --usb-id VVVV:PPPP
   ```

You can also set an environment variable. In bash, set the environment variable for one start:

```bash
MSI_RGB_USB_ID=VVVV:PPPP ./MSI-RGB-Control.AppImage
```

In fish, this command sets the environment variable for the current shell session:

```fish
set -x MSI_RGB_USB_ID VVVV:PPPP
./MSI-RGB-Control.AppImage
```

To set the environment variable for one start in fish, enter this command:

```fish
env MSI_RGB_USB_ID=VVVV:PPPP ./MSI-RGB-Control.AppImage
```

If more than one ID is available, the application uses the first applicable ID in this sequence:

1. The `--usb-id` option
2. The `MSI_RGB_USB_ID` environment variable
3. The saved `usb_id` in `state.json`
4. The default ID, `1038:1122`

The application can load previous `state.json` files that do not contain `usb_id`. For these files, it uses the default ID unless you specify a different ID.

#### Step 5: Make sure that the application operates correctly

1. Look at the status area in the top bar.
2. Make sure that it shows a green **Controller VVVV:PPPP ready** message with your vendor ID and product ID.

If there is a problem, find the applicable condition below.

- **Permission denied**, or the status area shows that you cannot write to the device:
  - The udev rule is possibly missing, or it contains an incorrect ID.
  - Your session possibly did not get the new permission.

  1. Do step 2 again.
  2. End your user session.
  3. Start a new user session.

  As an alternative to a new session, do these steps:

  1. Disconnect the external controller.
  2. Connect the external controller again.

- **Device not found**: The application tries to find a controller with a different ID.
  1. Set the ID that you found in step 1. Use **Controller…**, `--usb-id`, or `MSI_RGB_USB_ID`.

- **The colors are on incorrect keys**, or the logo, light bar, or power button is incorrect:
  1. Open **Logo, Light Bar & Profiles**.
  2. Use the LED mapper.

  The key map and the LED codes are for the MSI Stealth.

- **The ID is `1770:ff00`**, or the laptop has an previous MSI/SteelSeries Engine device:
  - The application does not operate with this protocol.

### Other udev permission options

The file `udev/99-msi-rgb-control.rules` in the repository uses the default ID:

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1038", ATTRS{idProduct}=="1122", MODE="0660", TAG+="uaccess"
```

If you cloned the repository and your ID is `1038:1122`, you can install this file instead of the rule in step 2:

1. Go to the directory of the repository.
2. Enter these commands:

   ```bash
   sudo cp udev/99-msi-rgb-control.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

<details>
<summary>If your distribution does not use uaccess</summary>

If your distribution does not use uaccess, use one of these two rules. Replace `VVVV` and `PPPP` with your vendor ID and product ID.

**CAUTION:** Do not use the first rule if you want to limit access to the controller. This rule lets all local users read the controller data and write to the controller.

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="VVVV", ATTRS{idProduct}=="PPPP", MODE="0666"
```

The second rule gives access only to the root user and the `plugdev` group:

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="VVVV", ATTRS{idProduct}=="PPPP", MODE="0660", GROUP="plugdev"
```

1. Replace the contents of `/etc/udev/rules.d/99-msi-rgb-control.rules` with your selected rule.
2. If you selected the second rule, enter this command to add your user to the `plugdev` group:

   ```bash
   sudo usermod -aG plugdev "$USER"
   ```

3. Load the udev rules again as in step 2.
4. End your user session.
5. Start a new user session.

</details>

### Build the AppImage from source

These items are necessary to make the AppImage:

- **Python 3**
- **hidapi** (`libhidapi-hidraw`). The build puts this library into the AppImage.
- **fuse2** / `libfuse2`. The AppImage and `appimagetool` use FUSE.
- A virtual environment in `.venv` with PyInstaller and PySide6. The build script uses `.venv/bin/python`.
- `tools/appimagetool`. Git ignores the `tools/` directory, and the repository does not contain this directory.

1. Enter these commands to clone the repository:

   ```bash
   git clone https://github.com/Tall3/msi-rgb-control.git
   cd msi-rgb-control
   ```

2. Enter these commands to make the virtual environment, install the packages, and make the `tools` directory:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install --upgrade pip
   .venv/bin/pip install pyinstaller PySide6
   mkdir -p tools
   ```

3. Download appimagetool for x86_64.
4. Save appimagetool as `tools/appimagetool`.
5. Enter this command to make appimagetool executable:

   ```bash
   chmod +x tools/appimagetool
   ```

6. Enter these commands to make the AppImage:

   ```bash
   chmod +x build-appimage.sh
   ./build-appimage.sh
   ```

The build makes `MSI-RGB-Control.AppImage` in the main directory of the project. Start this file as step 3 shows.

To start the application directly from the source code, do these steps:

1. Install the udev rule as step 2 shows.
2. Install hidapi from your distribution, for example `hidapi` or `libhidapi-hidraw`.
3. Enter these commands:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install PySide6
   # Install hidapi from your distribution (for example hidapi / libhidapi-hidraw)
   .venv/bin/python main.py
   ```

The application has these command-line options:

- `python3 main.py --dry-run` starts the user interface. The application does not write data to the hardware.
- `python3 main.py --self-test` simulates data for keys, the logo, the light bar, and presets. It also examines the animated preview and the key information.
- `python3 main.py --version` shows `MSI RGB Control 2.14`.
- `python3 main.py --usb-id VVVV:PPPP` selects the controller for one start of the application.

## Credits & licenses

MSI RGB Control uses earlier Linux projects for MSI keyboards:

- **Askannz (Robin Lange)** made [msi-perkeyrgb](https://github.com/Askannz/msi-perkeyrgb) (MIT). This project supplied the HID code, the key codes, and the SteelSeries hardware presets. Its license is in [`vendor/LICENSE.msi-perkeyrgb`](vendor/LICENSE.msi-perkeyrgb).
- **fenyx** made **[msi-lightbar-linux](https://github.com/fenyxsomnia/msi-lightbar-linux)** (MIT). This project supplied the `0x0e` matrix protocol and the profiles. It also supplied the controls for the logo and the light bar. Its license is in [`vendor/LICENSE.msi-lightbar`](vendor/LICENSE.msi-lightbar).
- **Gibtnix** and the contributors made [MSIKLM](https://github.com/Gibtnix/MSIKLM) (GPL-3.0). This was an early project to control MSI keyboard RGB lights on Linux. It was an example for later projects.
- **PySide6 / Qt 6** (LGPL-3.0) supplies the graphical user interface.
- **hidapi** lets the application communicate with the HID controller.
- **Grok**

This project uses the **MIT License**. Refer to [`LICENSE`](LICENSE).

The files in `vendor/` keep the licenses of their original projects. If you distribute this project to other persons, keep these files.
