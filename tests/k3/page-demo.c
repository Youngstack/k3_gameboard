#define _GNU_SOURCE
#include "platform/k3/platform.h"

#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static void map_cases(const char *good, const char *bad)
{
    uint32_t map[K3_KEY_CAPACITY] = {0};
    assert(k3_map_load(good, map) == 0);
    assert(map[30] == 1 && map[48] == 2 && map[105] == 5 && map[16] == 8);
    assert(k3_map_load(bad, map) == -1 && errno == EINVAL);
    assert(map[30] == 1); /* failed config did not overwrite old data */
    assert(k3_map_load("relative-keymap", map) == -1 && errno == EINVAL);
    assert(k3_event_open_readonly("/dev/input/eventA") == -1 && errno == EINVAL);
}

static void feed(int fd, unsigned type, unsigned code, int value)
{
    struct input_event raw;
    memset(&raw, 0, sizeof(raw));
    raw.type = (unsigned short)type;
    raw.code = (unsigned short)code;
    raw.value = value;
    assert(write(fd, &raw, sizeof(raw)) == (ssize_t)sizeof(raw));
}

static void input_cases(void)
{
    int p[2];
    struct k3_input in = {-1, {0}};
    struct k3_event e;
    assert(pipe(p) == 0);
    in.fd = p[0];
    in.action_by_code[30] = 1;
    in.action_by_code[116] = 1; /* Guard independently of parsing. */
    assert(k3_input_read(&in, &e, 0) == 0);
    feed(p[1], EV_SYN, SYN_REPORT, 0);
    feed(p[1], EV_KEY, 30, 1);
    feed(p[1], EV_KEY, 30, 2);
    feed(p[1], EV_KEY, 30, 0);
    feed(p[1], EV_KEY, 116, 1);
    feed(p[1], EV_KEY, 180, 1);
    assert(k3_input_read(&in, &e, 0) == 1 && e.key == 30 && e.action == 1 && e.edge == K3_PRESS);
    assert(k3_input_read(&in, &e, 0) == 1 && e.action == 1 && e.edge == K3_REPEAT);
    assert(k3_input_read(&in, &e, 0) == 1 && e.action == 1 && e.edge == K3_RELEASE);
    assert(k3_input_read(&in, &e, 0) == 1 && e.key == 116 && e.action == 0);
    assert(k3_input_read(&in, &e, 0) == 1 && e.key == 180 && e.action == 0);
    assert(k3_input_read(&in, &e, 0) == 0);
    assert(k3_input_any_held(&in) == -1 && errno == ENOTTY);
    feed(p[1], EV_SYN, SYN_DROPPED, 0);
    assert(k3_input_read(&in, &e, 10) == -1 && errno == EOVERFLOW);
    close(p[1]);
    assert(k3_input_read(&in, &e, 10) == -1 && errno == ENODEV);
    k3_input_close(&in);
    assert(in.fd == -1);
}

static void flood_cases(void)
{
    int p[2], status;
    pid_t child;
    struct k3_input in = {-1, {0}};
    struct k3_event e;
    assert(pipe(p) == 0);
    child = fork();
    assert(child >= 0);
    if (child == 0) {
        unsigned i;
        close(p[0]);
        for (i = 0; i < 800; i++)
            feed(p[1], EV_SYN, SYN_REPORT, 0);
        close(p[1]);
        _exit(0);
    }
    in.fd = p[0];
    assert(k3_input_read(&in, &e, 2000) == -1 && errno == EOVERFLOW);
    close(p[1]);
    k3_input_close(&in);
    assert(waitpid(child, &status, 0) == child);
}

static void display_cases(const char *good, const char *bad, const char *slow, const char *image,
                          const char *pid_file)
{
    int64_t t;
    FILE *fp;
    long pid;
    int rc;
    assert(setenv("FAKE_EXPECTED_IMAGE", image, 1) == 0);
    assert(setenv("FAKE_PID_FILE", pid_file, 1) == 0);
    assert(k3_display_check(good, 500) == 0);
    assert(k3_display_draw(good, image, 500) == 0);
    assert(k3_display_draw(bad, image, 500) == -1 && errno == EIO);
    assert(k3_display_draw(good, "/does/not/exist/test-m1.pgm", 500) == -1 && errno == ENOENT);
    t = k3_now_ms();
    rc = k3_display_draw(slow, image, 180);
    assert(rc == -1 && errno == ETIMEDOUT);
    assert(k3_now_ms() - t < 1800);
    fp = fopen(pid_file, "r");
    assert(fp && fscanf(fp, "%ld", &pid) == 1);
    fclose(fp);
    assert(kill((pid_t)pid, 0) == -1 && errno == ESRCH);
}

int main(int argc, char **argv)
{
    assert(argc == 8);
    map_cases(argv[1], argv[2]);
    input_cases();
    flood_cases();
    display_cases(argv[3], argv[4], argv[5], argv[6], argv[7]);
    puts("PASS: maps/reserved keys, evdev edges/drain/flood/loss, FBInk argv/failure/timeout cleanup (host fakes only)");
    return 0;
}
