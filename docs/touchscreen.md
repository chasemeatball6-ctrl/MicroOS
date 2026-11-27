# Touchscreen

MicroOS reads touch input directly from Linux evdev devices (`/dev/input/event*`), supports both
single-touch (resistive XPT2046/ADS7846) and multitouch (protocol B) panels, and re-scans for
devices every two seconds so USB touch panels can be plugged in at any time.

## Gestures

| Gesture | Result |
|---|---|
| Tap | activate |
| Double tap | zoom (Gallery), skip ±10 s (Video), lock screen (home background) |
| Long press (500 ms, adjustable) | context menu / home-screen edit mode |
| Drag / swipe | scroll lists (with momentum), switch home pages, swipe notifications away |
| Swipe up from the bottom | app drawer (home) · home (gesture navigation) · hold for recent apps |
| Pull down from the top | notification shade and quick settings |
| Swipe in from the left/right edge | back |
| Pinch (multitouch panels) | zoom in Gallery |

## Calibration

**Settings → Touchscreen → Calibrate touchscreen** shows five targets; touch the centre of each.
MicroOS solves a least-squares affine transform (handles offset, scale, skew and small rotations)
and shows *Save* / *Retry*. *Reset calibration* returns to the identity transform. Calibration is done
in the panel's physical space, so it stays correct after you rotate the screen.

If the axes are completely wrong (touching left moves right, or horizontal touches move vertically),
first fix them with **Swap X and Y**, **Invert X**, **Invert Y**, then calibrate.

Calibration can also be started from the setup wizard (*Touchscreen* page).

## Rotation

With *Rotate touch input with the screen* on (default), touch points are transformed with the same
rotation as the picture. Turn it off only for touch panels that are not physically attached to the
display.

## Adjustments

* Long-press delay 300–1000 ms, double-tap speed 200–600 ms (Settings → Touchscreen or Accessibility)
* Display scaling and text size make all touch targets larger (Settings → Display)
* *Show touches* draws a circle where the screen is touched (useful for checking alignment)
* Test area in Settings → Touchscreen reports the recognised gesture live

## SPI touchscreens

Enable the driver overlay for your panel in `config.txt` (MicroOS section); most 3.5" panels use the
`ads7846` touch controller included in their overlay. After a reboot, check **Settings → Touchscreen**
shows *Detected* and **Recovery → Touch, mouse & keyboard** lists the device.
