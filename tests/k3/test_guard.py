"""Exercise installer-shell entrypoints using a fake host process, never evdev."""
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

sandbox = Path(sys.argv[1]).resolve()
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
package = sandbox / "package"
launcher = package / "launch-test.sh"
stopper = package / "stop.sh"
guard = package / ".run" / "state"

# Linux host can signal an exited child only until wait(); after cleanup the
# captured PID must not identify any live demo. The package never needs a host VM.
def launch(mode, seconds=2, allow=True):
    keymap = sandbox / mode
    keymap.write_text("host launcher stub only\n")
    opts = [
        "sh", launcher, "--event", "/dev/input/event0", "--map", keymap,
        "--fbink", sandbox / "fbink good", "--seconds", str(seconds),
    ]
    if allow:
        opts.append("--verified-no-conflict")
    return subprocess.Popen(opts, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def ready(run):
    for _ in range(100):
        if guard.exists() and guard.read_text().strip():
            pid = int(guard.read_text().split()[0])
            try:
                if Path(f"/proc/{pid}/exe").resolve(strict=True) == package / "page-demo":
                    return pid
            except FileNotFoundError:
                pass
        assert run.poll() is None, run.communicate()
        time.sleep(0.02)
    raise AssertionError("fake demo did not publish run state")


def no_process(pid):
    assert not Path(f"/proc/{pid}").exists(), pid


def idle():
    assert not (package / ".run").exists()


if launch("normal", allow=False).communicate(timeout=2)[1].strip() == "":
    raise AssertionError("no-conflict confirmation was not checked")
idle()
for _ in range(2):
    p = launch("normal")
    assert p.communicate(timeout=3)[0].strip() == "normal" and p.returncode == 0
    idle()
p = launch("fault")
p.communicate(timeout=3)
assert p.returncode != 0
idle()
p = launch("manual")
pid = ready(p)
# A concurrent launch must not overwrite the state of the first app.
second = launch("normal")
second.communicate(timeout=3)
assert second.returncode != 0 and guard.read_text().split()[0] == str(pid)
subprocess.run(["sh", stopper], check=True, capture_output=True, timeout=6)
stdout, stderr = p.communicate(timeout=3)
assert p.returncode == 0 and "manual_exit" in stdout, (stdout, stderr)
no_process(pid)
idle()

# Verify a wrong start time cannot signal unrelated or reused PIDs.
runlock = package / ".run"
runlock.mkdir()
guard.write_text(f"{os.getpid()} 0\n")
subprocess.run(["sh", stopper], check=True, capture_output=True, timeout=2)
guard.unlink()
runlock.rmdir()

# This test intentionally keeps the dummy process alive, including past TERM.
p = launch("watchdog", seconds=1)
pid = ready(p)
stdout, stderr = p.communicate(timeout=13)
assert p.returncode != 0 and "监护达到上限" in stderr, (stdout, stderr)
no_process(pid)
idle()
print("PASS: launch guard, duplicate-run lock, repeated start, normal/fault/manual exit, stale PID, watchdog termination (host fakes only)")
