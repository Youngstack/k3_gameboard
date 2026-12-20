#!/usr/bin/env python3
"""Build a deterministic staging ZIP, never a firmware update or a device installer."""
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PGMS = ("call", "selected-a", "selected-b", "confirmed-a", "confirmed-b",
        "archive-1", "archive-2", "zh-24", "zh-26", "zh-28")


def validate_elf(path):
    out = subprocess.check_output([os.environ.get("K3_READELF","readelf"), "-W", "-h", "-l", "-A", str(path)],
                                  text=True, env={**os.environ,"LC_ALL":"C"})
    if not re.search(r"Machine:\s+ARM\b", out) or not re.search(r"Class:\s+ELF32\b", out):
        raise ValueError(f"{path}: not ELF32 ARM")
    if not re.search(r"Tag_CPU_arch:\s+v6\s*$", out, re.M):
        raise ValueError(f"{path}: not ARMv6")
    if "INTERP" in out or "hard-float ABI" in out or "DYNAMIC" in out:
        raise ValueError(f"{path}: expected static soft-float executable")
    if "soft-float ABI" not in out:
        raise ValueError(f"{path}: soft-float ABI not attested")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--proofs", type=Path, default=Path("dist/proofs"))
    p.add_argument("--output", type=Path, default=Path("dist/m1"))
    args = p.parse_args()
    sources = {"probe": ROOT/"dist/k3/probe","page-demo": ROOT/"dist/k3/page-demo"}
    for path in sources.values():
        validate_elf(path)
    for name in ("probe.sh", "launch-test.sh", "stop.sh", "guard-process.sh"):
        sources[name] = ROOT/"device"/name
    for name in PGMS:
        sources[f"pages/{name}.pgm"] = args.proofs/f"{name}.pgm"
    sources["INSTALL.zh-CN.md"] = ROOT/"docs/k3-recovery.md"
    sources["M1-TEST.md"] = ROOT/"docs/M1-TEST.md"
    sources["input-test.md"] = ROOT/"device/input-test.md"
    sources["k3-keys.json"] = ROOT/"profiles/k3-keys.json"
    files = {name: path.read_bytes() for name,path in sources.items()}
    if any(not data for data in files.values()):
        raise ValueError("empty input")
    items = []
    for name, data in sorted(files.items()):
        if name.endswith(".pgm"):
            if len(data) != 480015 or data[:15] != b"P5\n600 800\n255\n" or any(x%17 for x in data[15:]):
                raise ValueError(f"invalid PGM: {name}")
        items.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    files["manifest.json"] = (json.dumps({
        "kind":"dianxi-m1-device-lab","version":1,"hardware_verdict":"NOT TESTED",
        "external_dependencies":["适用于 Kindle 3 的 FBInk，实验包未捆绑", "当前设备实测按键映射"],
        "files":items}, ensure_ascii=False, indent=2)+"\n").encode()
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n"
        for name,data in sorted(files.items())).encode()
    args.output.mkdir(parents=True, exist_ok=True)
    dest = args.output/"dianxi-k3-m1.zip"
    with TemporaryDirectory(dir=args.output) as work:
        tmp = Path(work)/dest.name
        with ZipFile(tmp,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
            for name,data in sorted(files.items()):
                zi = ZipInfo(f"dianxi-m1/{name}", (2026,1,1,0,0,0))
                perms = 0o755 if name in ("probe","page-demo") or name.endswith(".sh") else 0o644
                zi.external_attr = (stat.S_IFREG | perms) << 16
                z.writestr(zi,data,compress_type=ZIP_DEFLATED,compresslevel=9)
        tmp.replace(dest)
    print(f"{dest}: {dest.stat().st_size} bytes SHA256={hashlib.sha256(dest.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
