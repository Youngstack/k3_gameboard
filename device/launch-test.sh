#!/bin/sh
set -efu

usage() {
    echo '用法：sh launch-test.sh --event /dev/input/eventN --map /ABS/keymap.txt --fbink /ABS/fbink [--seconds 120] --verified-no-conflict' >&2
    exit 2
}
[ "$#" -ge 1 ] || usage
event=
map=
fbink=
seconds=
verified=
while [ "$#" -gt 0 ]; do
    case $1 in
        --event) [ "$#" -gt 1 ] && [ -z "$event" ] || usage; event=$2; shift ;;
        --map) [ "$#" -gt 1 ] && [ -z "$map" ] || usage; map=$2; shift ;;
        --fbink) [ "$#" -gt 1 ] && [ -z "$fbink" ] || usage; fbink=$2; shift ;;
        --seconds) [ "$#" -gt 1 ] && [ -z "$seconds" ] || usage; seconds=$2; shift ;;
        --verified-no-conflict) [ -z "$verified" ] || usage; verified=yes ;;
        *) usage ;;
    esac
    shift
done
[ "$verified" = yes ] || {
    echo '请先执行只读逐键观察，确认原厂界面不会同时执行这些动作。' >&2
    usage
}
case $event in /dev/input/event*) ;; *) usage ;; esac
case ${event#/dev/input/event} in ''|*[!0-9]*) usage ;; esac
case $map in /*) ;; *) usage ;; esac
case $fbink in /*) ;; *) usage ;; esac
seconds=${seconds:-120}
case $seconds in *[!0-9]*|0*) usage ;; esac
[ "${#seconds}" -le 3 ] && [ "$seconds" -le 600 ] || usage

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
. "$root/guard-process.sh"
[ -x "$root/page-demo" ] && [ -d "$root/pages" ] && [ -x "$fbink" ] &&
    [ -r "$map" ] || { echo '缺少已验证可执行文件、按键表或图片目录。' >&2; exit 1; }
umask 077
[ ! -L "$root/.run" ] && mkdir "$root/.run" 2>/dev/null || {
    echo '本测试目录已有运行锁；用 stop.sh 停止本测试。若锁已陈旧，用一个新目录重新解包。' >&2
    exit 1
}

app=
started=
watch=
watch_start=
cleanup() {
    if [ -n "$watch" ]; then
        if [ -n "$watch_start" ] && [ "$(start_of "$watch")" = "$watch_start" ]; then
            kill -TERM "$watch" 2>/dev/null || :
        fi
        wait "$watch" 2>/dev/null || :
    fi
    if [ -n "$app" ] && [ -z "$started" ]; then
        started=$(start_of "$app") || :
    fi
    if [ -n "$app" ] && [ -n "$started" ]; then
        stop_demo "$app" "$started"
        wait "$app" 2>/dev/null || :
    fi
    rm -f "$root/.run/state" "$root/.run/state.tmp"
    rmdir "$root/.run" 2>/dev/null || :
}
trap cleanup 0
trap 'exit 2' INT HUP TERM

"$root/page-demo" --event "$event" --map "$map" --fbink "$fbink" --pages "$root/pages" --seconds "$seconds" &
app=$!
if started=$(start_of "$app"); then
    printf '%s %s\n' "$app" "$started" > "$root/.run/state.tmp"
    mv -f "$root/.run/state.tmp" "$root/.run/state"
    (
        trap - 0
        trap 'exit 0' HUP INT TERM
        remaining=$((seconds + 5))
        while [ "$remaining" -gt 0 ]; do
            [ "$(start_of "$app")" = "$started" ] || exit 0
            # A foreground sleep, at most one second, keeps cancellation bounded
            # and avoids recording or signalling another independently reused PID.
            sleep 1
            remaining=$((remaining - 1))
        done
        echo '测试监护达到上限，只停止当前测试进程。' >&2
        stop_demo "$app" "$started"
    ) </dev/null >/dev/null &
    watch=$!
    watch_start=$(start_of "$watch") || :
fi
status=0
wait "$app" || status=$?
app=
exit "$status"
