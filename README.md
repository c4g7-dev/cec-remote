# CEC Remote

Control your TV over HDMI-CEC via a lightweight Flask API and Web UI, powered by a Banana Pi (or any Linux SBC with CEC support).

```
PC / Laptop                    Banana Pi              TV
    │                              │                  │
    │──── HTTP POST (LAN) ────────►│                  │
    │                              │──── CEC ────────►│
    │                              │   (HDMI Pin 13)  │
    │                              │                  │
```

The Banana Pi acts as a CEC bridge: it sits on the HDMI-CEC bus and exposes a simple REST API. Your PC sends HTTP requests at boot/shutdown to turn the TV on/off and switch inputs automatically.

## Features

- **Power control** – Turn TV on/off via CEC
- **HDMI input switching** – Switch between HDMI 1–3
- **Web UI** – Sleek dark remote control accessible from any browser
- **Auto on/off** – PC boot turns TV on, shutdown turns it off
- **Configurable** – HDMI port mapping adjustable via Web UI or API
- **Cross-platform** – Client scripts for Linux (bash) and Windows (PowerShell)

## Repository Structure

```
cec-remote/
├── server/
│   ├── cec_server_web.py      # Flask server + embedded Web UI
│   ├── config.json            # HDMI port configuration
│   └── cec-remote.service     # systemd service (server autostart)
└── client/
    ├── linux/
    │   ├── tv-on.sh           # Turn TV on (curl)
    │   ├── tv-off.sh          # Turn TV off (curl)
    │   └── tv-autopower.service  # systemd service (auto on/off)
    └── windows/
        ├── tv-on.ps1          # Turn TV on (PowerShell)
        ├── tv-off.ps1         # Turn TV off (PowerShell)
        └── setup-autostart.ps1   # Task Scheduler setup script
```

## Requirements

### Server (Banana Pi / SBC)

- Linux SBC with **HDMI-CEC support** (tested: Banana Pi M5 with Amlogic SM1)
- HDMI cable connected directly to the TV
- `cec-utils` and `python3-flask` (or `pip install flask`)

> **Note:** Not all boards have native CEC. The Banana Pi M5 has native CEC via the Amlogic AO-CEC controller, but the device tree node may need to be enabled first (see [Device Tree Fix](#device-tree-fix-banana-pi-m5) below). Boards without native CEC require a USB-CEC adapter (e.g. Pulse-Eight).

### Client (PC)

- **Linux:** `curl`
- **Windows:** PowerShell 5+ (built-in)

## Setup

### 1. Server – Install Dependencies

```bash
sudo apt update
sudo apt install -y cec-utils python3-flask
```

### 2. Server – Verify CEC Works

```bash
echo 'scan' | cec-client -s -d 1
```

You should see your TV listed. If not, check [Device Tree Fix](#device-tree-fix-banana-pi-m5) or verify your board supports CEC.

### 3. Server – Deploy

```bash
# Copy files
sudo cp server/cec_server_web.py /root/
sudo cp server/config.json /root/

# Install systemd service
sudo cp server/cec-remote.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cec-remote

# Verify
sudo systemctl status cec-remote
```

The Web UI is now available at `http://<BANANA-PI-IP>:5001`

### 4. Client – Linux PC

```bash
# Edit IP address in both scripts
nano client/linux/tv-on.sh   # Set BANANA_PI_IP
nano client/linux/tv-off.sh  # Set BANANA_PI_IP

# Install scripts
sudo cp client/linux/tv-on.sh /usr/local/bin/
sudo cp client/linux/tv-off.sh /usr/local/bin/
sudo chmod +x /usr/local/bin/tv-on.sh /usr/local/bin/tv-off.sh

# Install autostart service
sudo cp client/linux/tv-autopower.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable tv-autopower
```

### 5. Client – Windows PC

1. Copy `client/windows/` to `C:\CEC-Remote\`
2. Edit `tv-on.ps1` and `tv-off.ps1` — set the Banana Pi IP address
3. Run `setup-autostart.ps1` **as Administrator**

This creates two Task Scheduler entries:
- **CEC TV On** – triggers at Windows startup
- **CEC TV Off** – triggers on shutdown (Event ID 1074)

## Configuration

Edit via the Web UI settings panel or directly in `config.json`:

| Key | Default | Description |
|-----|---------|-------------|
| `controller_hdmi` | `3` | HDMI port the CEC controller (Banana Pi) is connected to |
| `pc_hdmi` | `1` | HDMI port the PC is connected to |
| `on_delay` | `1.5` | Seconds to wait after power-on before switching HDMI input |

**How it works:**
- **TV ON** → sends CEC power on → waits `on_delay` → switches to `pc_hdmi`
- **TV OFF** → switches to `controller_hdmi` → sends CEC standby

Switching to the controller port before standby ensures the Banana Pi stays active on the CEC bus for the next wake-up.

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/tv/on` | Turn TV on + switch to PC input |
| `POST` | `/tv/off` | Switch to controller input + standby |
| `POST` | `/tv/input/<1-3>` | Switch HDMI input |
| `GET`  | `/tv/status` | Get power state, current input, and config |
| `GET`  | `/config` | Get current configuration |
| `POST` | `/config` | Update configuration (JSON body) |

### Examples

```bash
# Turn TV on
curl -X POST http://192.168.0.66:5001/tv/on

# Switch to HDMI 2
curl -X POST http://192.168.0.66:5001/tv/input/2

# Update config
curl -X POST http://192.168.0.66:5001/config \
  -H 'Content-Type: application/json' \
  -d '{"controller_hdmi": 3, "pc_hdmi": 1}'
```

## Device Tree Fix (Banana Pi M5)

On Armbian, the CEC controller node in the device tree is disabled by default. If `cec-client` fails and `/dev/cec0` doesn't exist:

```bash
# Backup original DTB
sudo cp /boot/dtb/amlogic/meson-sm1-bananapi-m5.dtb \
       /boot/dtb/amlogic/meson-sm1-bananapi-m5.dtb.backup

# Decompile
sudo dtc -I dtb -O dts \
  /boot/dtb/amlogic/meson-sm1-bananapi-m5.dtb \
  -o /tmp/m5.dts

# Find the cec@280 node and apply these changes:
#   status = "disabled"  →  status = "okay"
# Add:
#   pinctrl-0 = <&cec_ao_b_h_pins>;
#   pinctrl-names = "default";
#   hdmi-phandle = <&hdmi_tx>;
#
# Tip: Use the Odroid C4 DTB (same SM1 SoC) as a working reference.

# Recompile
sudo dtc -q -I dts -O dtb /tmp/m5.dts \
  -o /boot/dtb/amlogic/meson-sm1-bananapi-m5.dtb

sudo reboot
```

After reboot, verify with `ls /dev/cec0`.

## Known Limitations

- **Samsung TVs (Anynet+):** Volume and mute control via CEC is not supported for the TV's built-in speakers. Samsung only routes CEC audio commands to external audio systems (e.g. soundbars). Power and HDMI switching work fine.
- **CEC exclusive access:** Only one process can use `/dev/cec0` at a time. Stop the service (`systemctl stop cec-remote`) before running `cec-client` manually.
- **Physical connection required:** CEC requires a direct HDMI connection between the SBC and the TV.

## Tested On

| Component | Details |
|-----------|---------|
| Server | Banana Pi M5 – Armbian 25.11 (Debian Bookworm) – Kernel 6.12 |
| TV | Samsung (Anynet+ / CEC 1.4) |
| Clients | Arch Linux, Windows 11 |

## Credits

Kind regards to **[Blitzrahmen](https://github.com/Blitzrahmen)** — contributor and friend who provided the original scripts and inspiration for this project.

## License

MIT
