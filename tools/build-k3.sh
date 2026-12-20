#!/bin/sh
set -eu
export LC_ALL=C

usage() {
    echo '用法：sh tools/build-k3.sh probe [OUT] | page-demo [OUT [APP_SOURCE ...]]' >&2
    exit 2
}
[ "$#" -ge 1 ] || usage
target=$1
shift
case $target in
    probe|page-demo) ;;
    *) usage ;;
esac

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$root"
out=${1:-dist/k3/$target}
[ "$#" -eq 0 ] || shift
case $out in
    /*) ;;
    *) out=$root/$out ;;
esac

cc=${K3_CC:-arm-kindle-linux-gnueabi-gcc}
readelf=${K3_READELF:-readelf}
command -v "$cc" >/dev/null 2>&1 || {
    echo "未找到 Kindle legacy ARMv6 工具链：$cc；见 toolchain/README.md。" >&2
    exit 1
}
command -v "$readelf" >/dev/null 2>&1 || {
    echo '缺少 readelf，不能核对目标 ELF。' >&2
    exit 1
}
case $("$cc" -dumpmachine) in
    arm*-linux-*) ;;
    *) echo '所选编译器不是 Linux ARM 目标，拒绝构建 K3 产物。' >&2; exit 1 ;;
esac

case $target in
    probe)
        [ "$#" -eq 0 ] || usage
        set -- src/platform/k3/selftest.c
        ;;
    page-demo)
        if [ "$#" -eq 0 ]; then
            set -- src/app/k3_demo.c src/core/m1.c
        fi
        ;;
esac

# Validate into the destination directory but only replace a known build on success.
mkdir -p "$(dirname -- "$out")"
tmp=$(mktemp -d "${out}.build.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 2' HUP INT TERM

"$cc" -std=c99 -Os -Wall -Wextra -Werror -Wpedantic \
    -march=armv6 -marm -mfloat-abi=soft -static \
    -ffunction-sections -fdata-sections \
    -Wl,--gc-sections,--build-id=none -s \
    -I src src/platform/k3/input.c src/platform/k3/display.c "$@" -lrt -o "$tmp/out"

"$readelf" -h -A -l -n -d "$tmp/out" > "$tmp/readelf.txt"
grep -E 'Class:[[:space:]]+ELF32' "$tmp/readelf.txt" >/dev/null
grep -E 'Machine:[[:space:]]+ARM$' "$tmp/readelf.txt" >/dev/null
grep -E 'Type:[[:space:]]+EXEC' "$tmp/readelf.txt" >/dev/null
grep -E 'Version5 EABI, soft-float ABI' "$tmp/readelf.txt" >/dev/null
grep -E 'Tag_CPU_arch: v6$' "$tmp/readelf.txt" >/dev/null
if grep -Eq 'INTERP|\(NEEDED\)|Tag_ABI_VFP_args: VFP registers' "$tmp/readelf.txt"; then
    echo '产物请求动态加载器、共享库或硬浮点调用 ABI，拒绝。' >&2
    exit 1
fi
if ! awk '
    /OS: Linux, ABI:/ {
        split($NF, v, ".");
        if (v[1] == 2 && v[2] == 6 && v[3] <= 26) accepted = 1
    }
    END { exit !accepted }
    ' "$tmp/readelf.txt"; then
    echo '产物未声明与 K3 兼容的内核 ABI 下限（需可查且不高于 Linux 2.6.26）。' >&2
    exit 1
fi

{
    printf 'target=%s\n' "$target"
    "$cc" --version | sed -n '1p'
    printf 'target_triple='; "$cc" -dumpmachine
    printf 'build_flags=armv6 ARM soft-float static C99\n'
    printf 'sha256='; sha256sum "$tmp/out" | awk '{print $1}'
    printf 'size_bytes='; wc -c < "$tmp/out"
    printf 'validation=ARMV6_ELF_INSPECTION_ONLY\nkindle_runtime=NOT_TESTED\n'
    cat "$tmp/readelf.txt"
} > "$tmp/info"
mv -f -- "$tmp/info" "$out.build-info.txt"
mv -f -- "$tmp/out" "$out"
printf 'ARMv6 build + ELF validated, Kindle runtime NOT TESTED: %s\n' "$out"
