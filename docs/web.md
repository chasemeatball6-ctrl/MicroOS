# Web (full browser) and focus mode

**Web** on the home screen dock opens a MicroOS screen with a search / address box (the MicroOS
on-screen keyboard works here), your shortcuts and recent sites. Press **Go** and the real browser
(Chromium) opens full screen with its normal tabs, address bar and Back button.

## Focus mode: why everything else closes

The Pi Zero 2 W has 512 MB of RAM. Chromium needs most of it, so MicroOS *steps aside*:

1. MicroOS remembers where you were and closes every app (it asks first if apps are open).
2. The MicroOS interface exits completely; `mos-session` starts the browser
   (`mos-web`: Chromium in the `cage` kiosk compositor, low-memory flags).
3. Close the browser window (the **X** at the top right, or Ctrl+Shift+Q) and MicroOS comes
   straight back to the Web screen: no boot animation and no PIN if you were unlocked.
   (If you were on the lock screen, the lock screen comes back.)

Swap (compressed RAM + an SD-card swap file) gives the browser extra room on heavy pages.

## Tips

* **Typing inside the browser needs a USB keyboard** - Chromium has no on-screen keyboard on
  Linux. Use the MicroOS Web screen (with its on-screen keyboard) to type addresses and searches.
* Touch: tap, scroll and pinch-zoom work. Mouse works too.
* Search engine: ⋮ menu → Search engine (DuckDuckGo, Google, Bing).
* Shortcuts: tap **Add**; hold a shortcut to remove it.
* **Lite Browser** (⋮ menu) is the old text-only reader: much lighter, for simple pages.
* Expect simple sites to be usable; heavy sites (big web apps, HD video) are slow on a Pi Zero 2 W.

## Status

Tested: the hand-off in the simulator (exit, resume, lock kept), and `mos-web` running Chromium in a
headless `cage` on a PC (screenshot, closing returns). **Not yet tested on a real Pi.**
