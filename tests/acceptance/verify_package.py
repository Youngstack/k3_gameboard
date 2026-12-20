#!/usr/bin/env python3
"""Read-only independent audit of the M1 staging ZIP (no device execution)."""

import argparse
import hashlib
import json
import re
import stat
import struct
from pathlib import Path
from zipfile import BadZipFile, ZipFile


FAMILY = "dianxi-m1/"
BASE = {
    "probe", "page-demo", "probe.sh", "launch-test.sh", "stop.sh",
    "INSTALL.zh-CN.md", "k3-keys.json", "guard-process.sh",
    "input-test.md", "M1-TEST.md",
}
PAGES = {
    f"pages/{name}.pgm" for name in (
        "call", "selected-a", "selected-b", "confirmed-a", "confirmed-b",
        "archive-1", "archive-2", "zh-24", "zh-26", "zh-28",
    )
}
METADATA = {"SHA256SUMS", "manifest.json"}
CHECKSUM = re.compile(r"([0-9a-f]{64})  (.+)")
PGM_HEADER = b"P5\n600 800\n255\n"
GRAYS = set(range(0, 256, 17))


def require(ok, description):
    if not ok:
        raise ValueError(description)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def validate_target(name, data):
    require(len(data) >= 52 and data[:7] == b"\x7fELF\x01\x01\x01",
            f"{name}: 需要小端 ELF32")
    typ, machine = struct.unpack_from("<HH", data, 16)
    require(typ in (2, 3) and machine == 40, f"{name}: 需要 ARM 可执行程序")
    phoff = struct.unpack_from("<I", data, 28)[0]
    flags, = struct.unpack_from("<I", data, 36)
    entsize, count = struct.unpack_from("<HH", data, 42)
    require((flags & 0x600) == 0x200, f"{name}: 需要 soft-float ELF ABI 标识")
    require(entsize == 32 and count > 0 and phoff + entsize * count <= len(data),
            f"{name}: 无完整的程序头")
    program_types = {
        struct.unpack_from("<I", data, phoff + entsize * i)[0] for i in range(count)
    }
    # PT_INTERP and PT_DYNAMIC. Avoid confusing a dynamically linked target
    # with a compatible standalone program. Kernel runtime is checked on K3.
    require(1 in program_types and not ({2, 3} & program_types),
            f"{name}: 需要不依赖动态加载器的目标程序")


def validate_package(path):
    expected = BASE | PAGES | METADATA
    data = {}
    with ZipFile(path) as zipped:
        infos = zipped.infolist()
        require(len(infos) == len(expected), "ZIP 文件数量与 M1 清单不符")
        for entry in infos:
            require(entry.filename.startswith(FAMILY), f"不在独立实验目录：{entry.filename}")
            name = entry.filename[len(FAMILY):]
            require(name in expected and name not in data, f"未声明或重复文件：{name}")
            perms = entry.external_attr >> 16
            require(stat.S_ISREG(perms) and 0 < entry.file_size <= 10_000_000,
                    f"拒绝空文件、特殊文件或超限文件：{name}")
            if name in {"probe", "page-demo", "probe.sh", "launch-test.sh", "stop.sh", "guard-process.sh"}:
                require(perms & 0o100, f"{name}: 没有归档可执行位")
            data[name] = zipped.read(entry)
    declared = {}
    for text in data["SHA256SUMS"].decode("utf-8").splitlines():
        match = CHECKSUM.fullmatch(text)
        require(match is not None, "SHA256SUMS 格式无效")
        digest, name = match.groups()
        require(name not in declared and name in data and name != "SHA256SUMS",
                f"SHA256SUMS 路径重复或未匹配：{name}")
        require(sha(data[name]) == digest, f"SHA256SUMS 不匹配：{name}")
        declared[name] = digest
    require(set(declared) == expected - {"SHA256SUMS"}, "SHA256SUMS 清单不完整")
    manifest = json.loads(data["manifest.json"])
    require(manifest["kind"] == "dianxi-m1-device-lab" and manifest["version"] == 1,
            "清单协议不匹配")
    require(manifest["hardware_verdict"] == "NOT TESTED",
            "M1 首轮设备实验包不能标为实机通过")
    payload = set()
    for item in manifest["files"]:
        name = item["path"]
        require(name not in METADATA and name in data and name not in payload,
                f"清单路径重复或未匹配：{name}")
        require(len(data[name]) == item["bytes"] and declared[name] == item["sha256"],
                f"清单字节数/校验和不符：{name}")
        payload.add(name)
    require(payload == BASE | PAGES, "清单缺少文件")
    for name in ("probe", "page-demo"):
        validate_target(name, data[name])
    for name in PAGES:
        raw = data[name]
        require(raw.startswith(PGM_HEADER) and len(raw) == len(PGM_HEADER) + 480000,
                f"{name}: 需要 600×800 P5 文件")
        require(not (set(raw[len(PGM_HEADER):]) - GRAYS), f"{name}: 有灰阶未经量化")
    return {
        "archive_sha256": sha(path.read_bytes()),
        "archive_file_count": len(data),
        "checksummed_file_count": len(declared),
        "gray_pages": len(PAGES),
        "target_elfs": 2,
        "hardware_verdict": "NOT TESTED",
        "result": "PASS",
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    args = cli.parse_args()
    try:
        result = validate_package(args.archive)
    except (ValueError, TypeError, OSError, KeyError, BadZipFile, struct.error) as exc:
        cli.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
