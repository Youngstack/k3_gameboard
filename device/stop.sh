#!/bin/sh
set -efu
[ "$#" -eq 0 ] || { echo '用法：sh stop.sh' >&2; exit 2; }
root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
. "$root/guard-process.sh"

if [ ! -f "$root/.run/state" ]; then
    echo '没有本目录的测试进程记录。'
    exit 0
fi
IFS=' ' read -r pid started extra < "$root/.run/state" || {
    echo '测试记录不完整，没有发送信号。' >&2
    exit 1
}
case $pid in ''|*[!0-9]*|0|1) exit 1 ;; esac
case $started in ''|*[!0-9]*) exit 1 ;; esac
[ -z "$extra" ] || exit 1
if ! is_own_demo "$pid" "$started"; then
    echo '记录已陈旧或不属于本测试，没有发送信号。'
    exit 0
fi
stop_demo "$pid" "$started"
if is_own_demo "$pid" "$started"; then
    echo '测试尚未退出；不继续发信号。核对界面，停止联调。' >&2
    exit 1
fi
echo '本目录测试已停止；如需重绘，按设备 Home 核对原厂界面。'
