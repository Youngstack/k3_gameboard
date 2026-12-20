"""Host integration: real launcher binary and a fake FBInk capturing raster requests."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from PIL import Image

ROOT = Path.cwd()
BINARY = ROOT / "dist/host/telegraph-lab"
ASSETS = ROOT / "dist/telegraph/pages"
UNLOCK = "A NEXT B NEXT NEXT OK "
FAKE = r'''#!/usr/bin/env python3
import os
from pathlib import Path
from shutil import copyfile
import sys

args = sys.argv[1:]
root = Path(os.environ["CAPTURE"])
idx = len(list(root.glob("*.args")))
(root / f"{idx:02d}.args").write_text("\n".join(args[:-1]))
if os.getenv("REJECT_PATCH") and args[0] == "-g":
    sys.exit(1)
if os.getenv("HANG_PATCH") and args[0] == "-g":
    import time
    time.sleep(30)
copyfile(args[-1], root / f"{idx:02d}.pgm")
'''


def run(keys, *, reject=False, force=False, hang=False, assets=ASSETS):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        fake = p / "fake"
        fake.write_text(FAKE)
        fake.chmod(0o700)
        env = dict(os.environ, CAPTURE=tmp, DIANXI_LAB_FULL=str(int(force)),
                   REJECT_PATCH="1" if reject else "", HANG_PATCH="1" if hang else "")
        r = subprocess.run([str(BINARY), "--pages", str(assets), "--script", "--fbink", str(fake)],
                           input="\n".join(keys.split()) + "\n", text=True, env=env,
                           capture_output=True, timeout=10, check=False)
        cmds = [cmd.read_text().splitlines() for cmd in sorted(p.glob("*.args"))]
        images = []
        for i in range(len(cmds)):
            file = p / f"{i:02d}.pgm"
            if not file.exists():
                images.append(None)
                continue
            with Image.open(file) as im:
                images.append(im.copy())
    return r, cmds, images


class Telegraph(unittest.TestCase):
    def test_composite_matches_full_and_gray_reveal(self):
        r, cmds, images = run(UNLOCK + "A A FULL EXIT")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(cmds[0], ["-f", "-i"])
        self.assertEqual(cmds[-1], cmds[0])
        self.assertEqual(cmds[1:6], [["-g", "x=30,y=208", "-i"]] * 5)
        self.assertEqual(cmds[6], ["-g", "x=30,y=348", "-i"])
        self.assertEqual(cmds[7:9], [["-g", "x=30,y=700", "-i"]] * 2)
        self.assertEqual([im.size for im in images], [(600,800)] + [(540,84)]*5
                         + [(540,292)] + [(540,70)]*2 + [(600,800)])
        self.assertEqual(min(images[7].get_flattened_data()), 170)
        self.assertEqual(min(images[8].get_flattened_data()), 0)
        self.assertTrue(all(v % 17 == 0 for im in images for v in im.get_flattened_data()))
        frame = images[0].copy()
        for fn, im in zip(cmds[1:-1], images[1:-1]):
            x, y = (int(v.split("=")[1]) for v in fn[1].split(","))
            frame.paste(im, (x,y))
        self.assertEqual(frame.tobytes(), images[-1].tobytes())

    def test_early_wrong_erase_cancel_and_no_double_submit(self):
        pre = "OK NEXT NEXT NEXT NEXT OK PREV OK BACK "
        r, _, _ = run(pre + UNLOCK + "B OK OK NEXT A EXIT")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("scene=0 count=0 error=1", r.stdout)
        self.assertIn("scene=0 count=3 error=2", r.stdout)
        self.assertIn("scene=0 count=2 error=1", r.stdout)
        self.assertEqual(r.stdout.count("update=picture"), 1)
        self.assertEqual(r.stdout.count("update=strip"), 1)
        self.assertNotIn("scene=2", r.stdout)

    def test_partial_failure_disables_partial_for_session(self):
        r, cmds, images = run(UNLOCK + "B EXIT", reject=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("switching to full-only", r.stderr)
        self.assertIsNone(images[1])
        self.assertEqual(sum(cmd[0] == "-g" for cmd in cmds), 1)
        baseline, _, full = run(UNLOCK + "B EXIT", force=True)
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        self.assertTrue(all(cmd == ["-f", "-i"] for cmd in cmds[2:]))
        self.assertEqual(images[-1].tobytes(), full[-1].tobytes())

    def test_hung_patch_is_bounded_and_redrawn(self):
        r, cmds, _ = run("A EXIT", hang=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(cmds), 3)
        self.assertIn("switching to full-only", r.stderr)

    def test_bad_assets_fail_before_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp)
            (bad / "base.pgm").write_bytes(b"P5\n600 800\n255\n")
            r, cmds, _ = run("EXIT", assets=bad)
        self.assertEqual(r.returncode, 2)
        self.assertIn("lab assets", r.stderr)
        self.assertFalse(cmds)


if __name__ == "__main__":
    unittest.main()
