#!/bin/sh
# Shared by launch-test.sh and stop.sh. No process matching by name or killing
# a PID taken from a file without checking executable identity and start time.

start_of() {
    case ${1:-} in ''|*[!0-9]*|0|1) return 1 ;; esac
    [ -r "/proc/$1/stat" ] || return 1
    IFS= read -r row 2>/dev/null < "/proc/$1/stat" || return 1
    fields=${row##*) }
    [ "$fields" != "$row" ] || return 1
    set -- $fields
    [ "$#" -ge 20 ] && [ "$1" != Z ] || return 1
    shift 19
    case $1 in ''|*[!0-9]*) return 1 ;; esac
    printf '%s\n' "$1"
}

is_own_demo() {
    [ "$(start_of "$1")" = "$2" ] && [ -n "$2" ] &&
        [ "$(readlink "/proc/$1/exe" 2>/dev/null)" = "$root/page-demo" ]
}

stop_demo() {
    target_pid=$1
    target_start=$2
    is_own_demo "$target_pid" "$target_start" || return 0
    kill -TERM "$target_pid" 2>/dev/null || :
    attempt=0
    while [ "$attempt" -lt 4 ] && is_own_demo "$target_pid" "$target_start"; do
        sleep 1
        attempt=$((attempt + 1))
    done
    if is_own_demo "$target_pid" "$target_start"; then
        # Last resort only for the exact demo process. FBInk has a parent-death
        # signal; there is no evdev grab. A wedged kernel cannot be recovered here.
        kill -KILL "$target_pid" 2>/dev/null || :
    fi
}
