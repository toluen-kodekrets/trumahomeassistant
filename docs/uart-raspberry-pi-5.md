# Enabling UART on Raspberry Pi 5 Using the SD Card

### Works for Home Assistant OS (supervised / appliance image)

This guide explains how to enable the hardware UART *by editing the SD card directly on another computer*.

This is currently the **most reliable** method for Raspberry Pi 5 with Home Assistant OS.

---

# 🧰 What You Need

* Your Raspberry Pi 5 SD card
* A computer with an SD card reader
* A text editor (Notepad++, VSCode, nano, anything)

---

# 📌 Step 1 — Shut down Home Assistant

From the UI:

```
Settings → System → Hardware → Power → Shutdown
```

Or via Terminal:

```bash
ha host shutdown
```

Wait until LEDs stop blinking.

Remove the SD card.

---

# 📌 Step 2 — Insert the SD card into your computer

Your PC will show a partition named:

```
hassos-boot
```

This is the Pi boot partition.

Inside, you will find:

* `config.txt`
* `firmware`
* `cmdline.txt`
* `overlays/`

---

# 📌 Step 3 — Edit `config.txt`

Open:

```
config.txt
```

Add the following lines **at the very bottom** (or anywhere under `[all]`):

```txt
# Enable UART for the LIN interface
enable_uart=1
dtoverlay=uart0
```

### Why?

* `enable_uart=1`
  enables the PL011 UART in the Pi 5 SoC

* `dtoverlay=uart0`
  exposes it on the GPIO header as `/dev/ttyAMA0`

This ensures the right hardware UART is active *before* Home Assistant boots.

---

# 📌 Step 4 — Ensure serial console is disabled (required)

Still in the `hassos-boot` partition, open:

```
cmdline.txt
```

Remove any of these if present:

```
console=ttyAMA0,115200
console=serial0,115200
```

The result should be **one single line**.
Do **NOT** add line breaks.

Remove only those entries. Keep everything else exactly as it is, especially
`root=...`: without it Home Assistant OS will not start.

---

# 📌 Step 5 — Save and eject the SD card

Make sure to:

* Save `config.txt`
* Save `cmdline.txt`
* Properly eject the SD card to avoid corruption

---

# 📌 Step 6 — Reinsert SD card & boot Pi 5

Insert the card back into your Raspberry Pi 5 and power it on.

Wait for Home Assistant to boot.

---

# 📌 Step 7 — Verify UART is working

Open:

```
Settings → System → Hardware → All Hardware
```

You should now see devices like:

```
/dev/ttyAMA0
/dev/ttyAMA10
/dev/ttyS0
```

The correct one for GPIO UART is usually:

```
/dev/ttyAMA0
```

---

# 📌 Step 8 — Configure the add-on

In the add-on configuration:

```yaml
uart_device: /dev/ttyAMA0
```

Restart the add-on.

If the add-on cannot open the UART, check the wiring and the device path.
