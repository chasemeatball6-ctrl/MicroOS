"""Unit tests for MicroOS core logic (run on any PC: python3 -m unittest discover -s tests -p 'test_unit*.py')."""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("MOS_SIMULATOR", "1")
os.environ["MOS_HOME"] = tempfile.mkdtemp(prefix="mosunit")

from microos.rotation import transform  # noqa: E402
from microos.display.metrics import Metrics  # noqa: E402


class RotationTests(unittest.TestCase):
    def test_round_trip_all_rotations(self):
        phys = (480, 320)
        for rot in (0, 90, 180, 270):
            lw, lh = transform.logical_size(phys, rot)
            for (x, y) in ((0, 0), (lw - 1, 0), (0, lh - 1), (lw - 1, lh - 1), (123, 45)):
                if x >= lw or y >= lh:
                    continue
                px, py = transform.logical_to_phys(x, y, phys, rot)
                self.assertTrue(0 <= px < phys[0] and 0 <= py < phys[1], (rot, x, y, px, py))
                self.assertEqual(transform.phys_to_logical(px, py, phys, rot), (x, y))

    def test_surface_rotation_matches_coordinate_maths(self):
        import pygame
        pygame.display.init()
        phys = (48, 32)
        for rot in (0, 90, 180, 270):
            lw, lh = transform.logical_size(phys, rot)
            canvas = pygame.Surface((lw, lh))
            canvas.fill((0, 0, 0))
            canvas.set_at((3, 5), (255, 0, 0))   # marker at a logical point
            out = transform.rotate_surface(canvas, rot)
            self.assertEqual(out.get_size(), phys)
            px, py = transform.logical_to_phys(3, 5, phys, rot)
            self.assertEqual(tuple(out.get_at((px, py)))[:3], (255, 0, 0), "rotation %d" % rot)

    def test_logical_size(self):
        self.assertEqual(transform.logical_size((480, 320), 90), (320, 480))
        self.assertEqual(transform.logical_size((480, 320), 180), (480, 320))

    def test_touch_orientation_fixes(self):
        self.assertEqual(transform.compose_touch(0.2, 0.7, swap_xy=True), (0.7, 0.2))
        x, y = transform.compose_touch(0.2, 0.7, invert_x=True, invert_y=True)
        self.assertAlmostEqual(x, 0.8)
        self.assertAlmostEqual(y, 0.3)

    def test_calibration_solver_recovers_affine(self):
        true = [0.9, 0.05, 0.03, -0.02, 1.1, -0.04]
        targets = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9), (0.5, 0.5)]
        # raw points that the true matrix maps onto the targets: invert by solving with swapped roles
        inv = transform.solve_affine([transform.compose_touch(x, y, matrix=true) for x, y in targets], targets)
        raw = [transform.compose_touch(x, y, matrix=None) for x, y in targets]
        m = transform.solve_affine(raw, targets)
        for (x, y), (tx, ty) in zip(raw, targets):
            a, b, c, d, e, f = m
            self.assertAlmostEqual(a * x + b * y + c, tx, places=6)
            self.assertAlmostEqual(d * x + e * y + f, ty, places=6)
        self.assertEqual(len(inv), 6)

    def test_calibration_rejects_collinear(self):
        with self.assertRaises(ValueError):
            transform.solve_affine([(0, 0), (0.5, 0.5), (1, 1)], [(0, 0), (0.5, 0.5), (1, 1)])


class MetricsTests(unittest.TestCase):
    def test_layout_classes(self):
        self.assertEqual(Metrics(320, 240).size_class, "compact")
        self.assertEqual(Metrics(480, 320).size_class, "normal")
        self.assertTrue(Metrics(320, 480).portrait)
        self.assertEqual(Metrics(1024, 600).size_class, "large")
        self.assertTrue(Metrics(1024, 600).two_pane)
        self.assertFalse(Metrics(480, 320).two_pane)

    def test_bigger_screens_get_more_room_not_just_bigger_widgets(self):
        small, big = Metrics(480, 320), Metrics(800, 480)
        self.assertGreater(big.wdp, small.wdp)      # more dp of content width
        self.assertGreater(big.scale, small.scale)  # and somewhat larger elements
        self.assertLess(big.scale / small.scale, 800 / 480.0)


class SettingsTests(unittest.TestCase):
    def test_defaults_set_persist_and_reset(self):
        from microos.core.config import Settings
        d = tempfile.mkdtemp()
        p = os.path.join(d, "s.json")
        s = Settings(p)
        self.assertEqual(s["theme.mode"], "dark")
        s.set("theme.mode", "light")
        s2 = Settings(p)
        self.assertEqual(s2["theme.mode"], "light")
        s2.reset("theme.")
        self.assertEqual(Settings(p)["theme.mode"], "dark")

    def test_corrupt_settings_fall_back_to_defaults(self):
        from microos.core.config import Settings
        d = tempfile.mkdtemp()
        p = os.path.join(d, "s.json")
        with open(p, "w") as f:
            f.write("{not json")
        s = Settings(p)
        self.assertEqual(s["display.rotation"], 0)
        self.assertTrue(os.path.exists(p + ".corrupt"))


class UtilTests(unittest.TestCase):
    def test_pin_hash(self):
        from microos.core import util
        h = util.hash_pin("2468")
        self.assertTrue(util.check_pin("2468", h))
        self.assertFalse(util.check_pin("1357", h))
        self.assertNotIn("2468", h)

    def test_human_size(self):
        from microos.core import util
        self.assertEqual(util.human_size(512), "512 B")
        self.assertEqual(util.human_size(1536), "1.5 KB")


class CalculatorTests(unittest.TestCase):
    def test_evaluator(self):
        from microos.applications.calculator import evaluate
        self.assertEqual(evaluate("2+3×4"), 14)
        self.assertAlmostEqual(evaluate("sqrt(16)+sin(90)"), 5.0)
        self.assertEqual(evaluate("(1+2"), 3)

    def test_evaluator_is_safe(self):
        from microos.applications.calculator import evaluate
        for bad in ("__import__('os')", "open('x')", "().__class__", "9**9**9"):
            with self.assertRaises(Exception):
                evaluate(bad)


class StorageTests(unittest.TestCase):
    def test_protected_paths(self):
        from microos.storage import storage
        from microos.core import paths
        for p in ("/", "/usr", "/etc/passwd", "/boot/firmware", paths.HOME, paths.USER_DIRS["Pictures"]):
            self.assertTrue(storage.is_protected(p), p)
        f = os.path.join(paths.USER_DIRS["Downloads"], "x.txt")
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w").close()
        self.assertFalse(storage.is_protected(f))


class WifiTests(unittest.TestCase):
    def test_qr_payload_escaping(self):
        from microos.network.wifi import qr_payload
        self.assertEqual(qr_payload("My;Net", "p:w"), "WIFI:T:WPA;S:My\\;Net;P:p\\:w;;")
        self.assertEqual(qr_payload("Open", ""), "WIFI:T:nopass;S:Open;;")

    def test_qr_wifi_parse_roundtrip(self):
        from microos.network.wifi import qr_payload
        from microos.applications.qrscanner import parse_wifi
        d = parse_wifi(qr_payload("Home;Net", "pa:ss"))
        self.assertEqual(d["S"], "Home;Net")
        self.assertEqual(d["P"], "pa:ss")


class UpdatePackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.priv = os.path.join(cls.tmp, "priv.pem")
        cls.pub = os.path.join(cls.tmp, "pub.pem")
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", cls.priv], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", cls.priv, "-pubout", "-out", cls.pub], check=True, capture_output=True)
        from microos.updates import package
        cls.pkg = package
        cls.upd = os.path.join(cls.tmp, "MicroOS-1.0.1.mosupd")
        package.build(ROOT, cls.upd, "1.0.1", cls.priv, notes="test")

    def test_valid_package_verifies(self):
        man, work = self.pkg.inspect(self.upd, self.pub, "1.0.0")
        self.assertEqual(man["version"], "1.0.1")
        shutil.rmtree(work)

    def test_wrong_key_rejected(self):
        other = os.path.join(self.tmp, "other.pem")
        op = os.path.join(self.tmp, "other_pub.pem")
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", other], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", other, "-pubout", "-out", op], check=True, capture_output=True)
        with self.assertRaises(self.pkg.UpdateError):
            self.pkg.inspect(self.upd, op, "1.0.0")

    def _tamper(self, fn):
        work = tempfile.mkdtemp()
        with tarfile.open(self.upd) as tf:
            tf.extractall(work)
        fn(work)
        out = os.path.join(self.tmp, "tampered.mosupd")
        with tarfile.open(out, "w:gz") as tf:
            for n in os.listdir(work):
                tf.add(os.path.join(work, n), arcname=n)
        return out

    def test_modified_file_rejected(self):
        def mod(w):
            with open(os.path.join(w, "payload", "microos", "version.py"), "a") as f:
                f.write("\n# evil\n")
        with self.assertRaises(self.pkg.UpdateError):
            self.pkg.inspect(self._tamper(mod), self.pub, "1.0.0")

    def test_modified_manifest_rejected(self):
        def mod(w):
            p = os.path.join(w, "manifest.json")
            m = json.load(open(p))
            m["version"] = "9.9.9"
            json.dump(m, open(p, "w"))
        with self.assertRaises(self.pkg.UpdateError):
            self.pkg.inspect(self._tamper(mod), self.pub, "1.0.0")

    def test_extra_file_rejected(self):
        def mod(w):
            open(os.path.join(w, "payload", "evil.py"), "w").write("x")
        with self.assertRaises(self.pkg.UpdateError):
            self.pkg.inspect(self._tamper(mod), self.pub, "1.0.0")

    def test_install_and_rollback(self):
        sysroot = tempfile.mkdtemp()
        state = tempfile.mkdtemp()
        pkg = self.pkg
        old = (pkg.VERSIONS, pkg.CURRENT, pkg.STATE)
        try:
            pkg.VERSIONS = os.path.join(sysroot, "versions")
            pkg.CURRENT = os.path.join(sysroot, "current")
            pkg.STATE = state
            os.makedirs(os.path.join(pkg.VERSIONS, "1.0.0", "microos"))
            pkg.switch_to("1.0.0")
            ver = pkg.install(self.upd, self.pub)
            self.assertEqual(ver, "1.0.1")
            self.assertEqual(pkg.current_version(), "1.0.1")
            self.assertTrue(os.path.exists(os.path.join(state, "update-pending.json")))
            self.assertIn('VERSION = "1.0.1"', open(os.path.join(pkg.CURRENT, "microos", "__init__.py")).read())
            self.assertEqual(pkg.rollback(), "1.0.0")
            self.assertEqual(pkg.current_version(), "1.0.0")
            self.assertGreaterEqual(len(pkg.history()), 2)
        finally:
            pkg.VERSIONS, pkg.CURRENT, pkg.STATE = old


class BackupTests(unittest.TestCase):
    def test_backup_and_restore(self):
        from microos.recovery import backup
        from microos.core import paths
        from microos.database import db
        db.x("INSERT INTO notes(title, body, updated) VALUES('keep', 'me', 0)")
        os.makedirs(paths.CONFIG_DIR, exist_ok=True)
        with open(os.path.join(paths.CONFIG_DIR, "settings.json"), "w") as f:
            json.dump({"theme.mode": "light"}, f)
        p = backup.create(False)
        db.x("DELETE FROM notes")
        with open(os.path.join(paths.CONFIG_DIR, "settings.json"), "w") as f:
            json.dump({"theme.mode": "dark"}, f)
        backup.restore(p)
        self.assertEqual(json.load(open(os.path.join(paths.CONFIG_DIR, "settings.json")))["theme.mode"], "light")
        self.assertEqual(db.q("SELECT title FROM notes")[0]["title"], "keep")


class BrowserTests(unittest.TestCase):
    def test_html_reader(self):
        from microos.applications.browser import Reader
        r = Reader("https://example.com/a/")
        r.feed("<html><head><title>T</title><script>x()</script></head><body><h1>Hello</h1><p>Some <a href='b'>link</a>"
               " text</p><ul><li>one</li></ul></body></html>")
        r.flush()
        self.assertEqual(r.title, "T")
        kinds = [k for k, _ in r.blocks]
        self.assertIn("h1", kinds)
        self.assertIn("li", kinds)
        links = [h for _, runs in r.blocks for _, h in runs if h]
        self.assertIn("https://example.com/a/b", links)
        self.assertNotIn("x()", str(r.blocks))


if __name__ == "__main__":
    unittest.main()
