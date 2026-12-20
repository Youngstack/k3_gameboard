#!/bin/sh
# Use the independently validated ARMv6 probe from the same directory.
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
[ -x "$root/probe" ] || {
    echo '未找到同目录的 ARMv6 probe；先构建并完整复制测试包。' >&2
    exit 1
}
exec "$root/probe" "$@"
