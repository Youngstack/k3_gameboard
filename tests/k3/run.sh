#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' 0
trap 'exit 2' HUP INT TERM
cd "$root"
cc=${HOST_CC:-cc}
"$cc" -std=c99 -O2 -Wall -Wextra -Werror -Wpedantic -I src \
    tests/k3/page-demo.c src/platform/k3/input.c src/platform/k3/display.c -lrt -o "$tmp/test-platform"
cat > "$tmp/map" <<'MAP'
# Host fixture only, not a Kindle keymap.
30 1
48 2
28 3
106 4
105 5
35 6
14 7
16 8
MAP
sed 's/^16 8$/116 8/' "$tmp/map" > "$tmp/bad-map"
cat > "$tmp/fbink good" <<'STUB'
#!/bin/sh
if [ "$#" -eq 1 ] && [ "$1" = --help ]; then exit 0; fi
[ "$#" -eq 3 ] && [ "$1" = -f ] && [ "$2" = -i ] && [ "$3" = "$FAKE_EXPECTED_IMAGE" ]
STUB
cat > "$tmp/fbink bad" <<'STUB'
#!/bin/sh
exit 2
STUB
cat > "$tmp/fbink slow" <<'STUB'
#!/bin/sh
printf '%s\n' "$$" > "$FAKE_PID_FILE"
exec sleep 60
STUB
chmod 700 "$tmp"/fbink*
img="$tmp/input [a] ; \$ dollar.pgm"
printf 'fixture' > "$img"
"$tmp/test-platform" "$tmp/map" "$tmp/bad-map" "$tmp/fbink good" "$tmp/fbink bad" \
    "$tmp/fbink slow" "$img" "$tmp/child-pid"
mkdir -p "$tmp/package/pages"
cp device/launch-test.sh device/stop.sh device/guard-process.sh "$tmp/package/"
"$cc" -std=c99 -O2 -Wall -Wextra -Werror -Wpedantic tests/k3/fake-demo.c -o "$tmp/package/page-demo"
# No /dev node is opened by the fake. No physical Kindle access is attempted.
python3 tests/k3/test_guard.py "$tmp"
