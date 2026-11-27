# Making your own MicroOS apps

MicroOS apps are small Python programs that use the same toolkit as the built-in apps, so they get
touch, mouse, keyboard, rotation and screen-size adaptation for free.

## 1. Create a folder

```
myapp/
├── manifest.json
└── main.py
```

`manifest.json`:

```json
{
  "id": "myapp",
  "name": "My App",
  "version": "1.0.0",
  "author": "You",
  "category": "Tools",
  "glyph": "star",
  "tagline": "One line shown in the Store",
  "description": "A longer description shown on the app's Store page.",
  "needs": [],
  "module": "main"
}
```

* `id`: 3–32 characters, lowercase letters, digits and `_`; must not be a system app's id.
* `glyph`: any icon name from `microos/interface/icons.py` (e.g. `star`, `music`, `game`, `globe`).
  A PNG at `~/.config/microos/icons/<id>.png` overrides the icon.
* `needs`: informational list shown in the Store — `internet`, `network`, `camera`, `audio`.

`main.py` — a complete counter app:

```python
from microos.launcher.appbase import App as BaseApp


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.count = 0

    def draw(self, ui, rect):
        # standard app bar with back button; returns the remaining content area
        content, action = self.header(ui, rect, "My App", [("reset", "refresh")])
        if action == "reset":
            self.count = 0
        ui.label(str(self.count), content.centerx, content.centery - ui.dp(40), 48, ui.t["accent"], True, anchor="c")
        if ui.button("myapp:add", (content.centerx - ui.dp(80), content.centery + ui.dp(10), ui.dp(160), ui.dp(44)), "Add one"):
            self.count += 1
            self.toast("Count is now %d" % self.count)
```

### The toolkit in one minute

* `draw(ui, rect)` is called every frame; lay everything out from `rect` so it adapts to any screen.
  Use `ui.dp(n)` for sizes and `ui.m.portrait`, `ui.m.compact`, `ui.m.two_pane` to choose layouts.
* Widgets return what happened: `ui.button(id, rect, label)`, `ui.row(...)`, `ui.toggle(...)`,
  `ui.slider(...)`, `ui.text_field(...)` → `(value, submitted)`, `ui.segmented(...)`.
  Give every widget a unique id string (prefix it with your app id).
* Lists: `microos.settings.form.Form(ui, rect, "myapp:list")` gives a scrolling form with `row`,
  `toggle`, `slider`, `button`, `text`, `section` and `custom`.
* Gestures: `ui.region(id, rect)` then `ui.clicked(id)`, `ui.long_pressed(id)`, `ui.dragging(id)`;
  keys typed this frame are in `ui.keys`.
* Shell services: `self.toast(msg)`, `self.notify(title, body)`, `self.shell.dialog(...)`
  (`microos.launcher.dialogs.Confirm/Prompt/Choice/Alert`), `self.shell.launch("files")`.
* Long work (network, files): `microos.core.util.Task(fn, *args)` runs in the background; check
  `task.done` / `task.result` in `draw`.
* Your own files: `microos.store.catalog.app_data_dir("myapp")`.
* Lifecycle hooks: `open(intent)`, `pause()`, `resume()`, `close()`, `back()` (return True if handled).
  Set `fullscreen = True` to hide the bars, `keep_alive = False` to close when left.

See `store_apps/` for real examples (Screen Cast, Sketchpad, Unit Converter, Snake).

## 2. Try it in the simulator

```bash
mkdir -p /tmp/mos-sim/.local/share/microos/apps
cp -r myapp /tmp/mos-sim/.local/share/microos/apps/
python3 -m microos --backend window --size 480x320 --home /tmp/mos-sim
```

## 3. Package and install it

```bash
build/make_mosapp.sh myapp ~/Desktop/myapp.mosapp
```

(Or just zip the folder's *contents* and rename the zip to `.mosapp`.)

Get the file onto the Pi — a USB drive, or **File Sharing** on the Pi: open the address it shows in
your PC's browser and upload into Downloads. Then **App Store → Add your own → Rescan → Install**.
The app appears on the home screen.

## 4. Publishing an online catalog (optional)

Host the `.mosapp` files and a `catalog.json` on any HTTPS server:

```json
{"apps": [{"id": "myapp", "name": "My App", "version": "1.0.1", "category": "Tools", "glyph": "star",
           "description": "...", "url": "https://example.com/myapp.mosapp",
           "sha256": "<sha256 of the file>"}]}
```

Set the address in **App Store → Add your own → Catalog address**. Downloads are checked against
`sha256`.

## Safety

Store apps run inside the MicroOS process with the `mos` user's permissions: they can read your
files and use the network. Only install apps you trust. Catalog apps shipped in the image are
read-only system files; apps from files or online catalogs are not reviewed by anyone.
