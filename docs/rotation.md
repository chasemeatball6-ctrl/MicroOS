# Rotation and adaptive layout

## Rotating the screen

The Pi Zero 2 W has no orientation sensor, so rotation is **manual**:

* **Quick settings → Rotate** (each tap rotates 90° clockwise)
* **Settings → Rotation** (choose 0°, 90°, 180° or 270°)
* **Setup wizard → Screen orientation**
* keyboard **Ctrl+Alt+R**

**Rotation lock** (quick settings or Settings → Rotation) blocks the quick tile and the shortcut so
the screen cannot be rotated by accident; Settings → Rotation always works. The choice is saved and
applied from the very first frame on the next boot.

Rotation happens in MicroOS itself (the logical canvas is rotated when it is copied to the
framebuffer), so it works on every display, including SPI panels whose drivers cannot rotate.
Touch input is transformed with the same rotation; mouse movement is applied in the rotated frame,
so moving the mouse right always moves the pointer right on screen.

## How layouts adapt

MicroOS measures the screen in density-independent units (dp). The scale factor grows more slowly
than the screen, so a bigger screen shows **more content**, not just bigger buttons:

| Screen | Scale | Space | Layout class |
|---|---|---|---|
| 320×240 | 0.84 | 381×286 dp | compact |
| 480×320 | 1.00 | 480×320 dp | normal |
| 320×480 (portrait) | 1.00 | 320×480 dp | normal |
| 800×480 | 1.27 | 630×378 dp | large, two-pane |
| 1024×600 | 1.46 | 701×411 dp | large, two-pane |

Examples of reorganisation (all from the same code, recomputed every frame):

* **Home**: grid columns/rows from available space; widgets collapse to one-row sizes on short screens;
  the dock becomes a vertical side rail on short landscape screens; items that don't fit continue on
  the next page instead of being shrunk.
* **Settings, Notes, Contacts**: list + detail side by side on wide screens; single list with
  page navigation on narrow screens.
* **Camera**: controls on the right in landscape, at the bottom in portrait.
* **Calculator**: scientific keys appear beside the keypad in landscape.
* **Calendar / Music / QR Generator**: content beside each other in landscape, stacked in portrait.
* **Recent apps**: horizontal cards in landscape, vertical in portrait.
* **Lock screen / PIN pad**: clock and pad side by side in landscape.
* **On-screen keyboard**: number row only on tall screens; shorter keys and no navigation bar on tiny
  landscape screens.

**Tablet mode** (automatic on big landscape screens such as a 1920×1080 or 1280×720 monitor):
a taskbar replaces the navigation bar and dock (back/home/recents, pinned apps, app drawer, running
apps), the app drawer and quick settings open as floating panels, the home grid is wider and centred,
lists use a readable centred column, the lock screen is side by side and the camera preview is larger.
Screenshots: `docs/screenshots/1080p/`. Note: full HD is a lot of pixels for the Pi Zero 2 W —
1280×720 (`video=HDMI-A-1:1280x720M@60` in cmdline.txt) is noticeably smoother.

Additional controls: **Settings → Display → Display scaling** (Small/Default/Large/Larger) and
**Text size**; **Accessibility → Bold text, High contrast, Magnifier**.

## Changing displays

MicroOS checks the framebuffer mode every 5 seconds; if you change the HDMI mode or panel, the
layout is recalculated automatically (or use Settings → Display → Re-detect display).
