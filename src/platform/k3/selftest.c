#define _GNU_SOURCE
#include "platform.h"

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <unistd.h>

static volatile sig_atomic_t stop_observer;
static void stop_signal(int sig)
{
    (void)sig;
    stop_observer = 1;
}

static void usage(FILE *to)
{
    fputs("Usage: probe --self-test --dir /mnt/us/dianxi-m1 --fbink /absolute/fbink\n"
          "       probe --devices | --observe /dev/input/eventN [seconds:1..30]\n"
          "       probe --check-map /absolute/keymap.txt\n"
          "No framebuffer write, EVIOCGRAB, suspend, RTC or system changes.\n", to);
}

static int die(const char *step)
{
    perror(step);
    return 1;
}

static int check_write_space(const char *directory)
{
    struct stat st;
    struct statvfs fs;
    char bounded[96] = {0};
    unsigned long block_bytes;
    uint64_t available;
    const char *p;
    if (!directory || strncmp(directory, "/mnt/us/", 8) != 0 ||
        strlen(directory) >= sizeof(bounded) || !directory[8]) {
        errno = EINVAL;
        return -1;
    }
    /* The test directory is a single child of /mnt/us, not arbitrary writable paths. */
    for (p = directory + 8; *p; p++)
        if (!(*p >= 'a' && *p <= 'z') && !(*p >= 'A' && *p <= 'Z') &&
            !(*p >= '0' && *p <= '9') && *p != '-' && *p != '_') {
            errno = EINVAL;
            return -1;
        }
    if (lstat(directory, &st) != 0)
        return -1;
    if (!S_ISDIR(st.st_mode)) {
        errno = ENOTDIR;
        return -1;
    }
    if (statvfs(directory, &fs) != 0 || access(directory, W_OK) != 0)
        return -1;
    if (fs.f_flag & ST_RDONLY) {
        errno = EROFS;
        return -1;
    }
    block_bytes = fs.f_frsize ? fs.f_frsize : fs.f_bsize;
    available = (uint64_t)fs.f_bavail * block_bytes;
    printf("userstore_available_bytes=%" PRIu64 "\n", available);
    if (available < 1024U * 1024U) {
        errno = ENOSPC;
        return -1;
    }
    return 0;
}

static int self_test(const char *directory, const char *fbink)
{
    struct utsname platform;
    struct fb_var_screeninfo info;
    struct fb_fix_screeninfo fixed;
    struct stat sb;
    int fd, result = 0;
    puts("probe_version=1");
    if (uname(&platform) != 0)
        return die("uname");
    printf("cpu=%s\nkernel=%s\n", platform.machine, platform.release);
    if (strcmp(platform.machine, "armv6l") != 0 && strcmp(platform.machine, "armv6") != 0) {
        fputs("probe: this invocation is not on the expected CPU; no target checks run\n", stderr);
        return 1;
    }
    fd = open("/dev/fb0", O_RDONLY);
    if (fd < 0 && errno == ENOENT)
        fd = open("/dev/fb/0", O_RDONLY);
    if (fd < 0)
        return die("framebuffer open (read only)");
    if (fstat(fd, &sb) != 0 || !S_ISCHR(sb.st_mode) ||
        ioctl(fd, FBIOGET_VSCREENINFO, &info) != 0 ||
        ioctl(fd, FBIOGET_FSCREENINFO, &fixed) != 0) {
        close(fd);
        return die("framebuffer geometry");
    }
    close(fd);
    printf("fb_width=%u\nfb_height=%u\nfb_bpp=%u\nfb_stride=%u\n",
        (unsigned)info.xres, (unsigned)info.yres, (unsigned)info.bits_per_pixel,
        (unsigned)fixed.line_length);
    if (info.xres != 600 || info.yres != 800 || info.bits_per_pixel != 4 || fixed.line_length != 300) {
        fputs("probing completed; geometry differs from M1 portrait profile\n", stderr);
        result = 1;
    }
    if (check_write_space(directory) != 0)
        result = die("user storage: path, permission or free space");
    if (k3_display_check(fbink, 3000) != 0)
        result = die("FBInk --help");
    else
        puts("fbink_help_exit=0");
    if (!result)
        puts("probe_result=pass\ninteractive_display=NOT_TESTED");
    return result;
}

static int devices(void)
{
    unsigned n, count = 0;
    for (n = 0; n < 32; n++) {
        char path[64], label[80] = {0};
        int fd;
        unsigned i;
        (void)snprintf(path, sizeof(path), "/dev/input/event%u", n);
        fd = k3_event_open_readonly(path);
        if (fd < 0)
            continue;
        if (ioctl(fd, EVIOCGNAME(sizeof(label) - 1U), label) < 0)
            strcpy(label, "unavailable");
        for (i = 0; label[i]; i++)
            if ((unsigned char)label[i] < 32 || (unsigned char)label[i] > 126)
                label[i] = '?';
        printf("%s name=%s\n", path, label);
        close(fd);
        count++;
    }
    if (count == 0) {
        fputs("no readable /dev/input/event0..31 nodes\n", stderr);
        return 1;
    }
    return 0;
}

static int observe(const char *path, unsigned seconds)
{
    struct k3_input in = {-1, {0}};
    struct sigaction action;
    int64_t deadline;
    unsigned rows = 0;
    in.fd = k3_event_open_readonly(path);
    if (in.fd < 0)
        return die("observer open");
    memset(&action, 0, sizeof(action));
    action.sa_handler = stop_signal;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGINT, &action, NULL) != 0 ||
        sigaction(SIGTERM, &action, NULL) != 0 ||
        sigaction(SIGHUP, &action, NULL) != 0) {
        k3_input_close(&in);
        return die("observer signals");
    }
    deadline = k3_now_ms();
    if (deadline < 0) {
        k3_input_close(&in);
        return die("monotonic time");
    }
    deadline += (int64_t)seconds * 1000;
    printf("observe=%s seconds=%u (one test key at a time; no input grab)\n", path, seconds);
    fflush(stdout);
    while (!stop_observer && rows < 128) {
        struct k3_event event;
        int64_t now = k3_now_ms();
        int rc;
        if (now < 0) {
            k3_input_close(&in);
            return die("monotonic time");
        }
        if (now >= deadline)
            break;
        rc = k3_input_read(&in, &event, deadline - now > 200 ? 200 : (int)(deadline - now));
        if (rc < 0 && errno == EINTR)
            continue;
        if (rc < 0) {
            k3_input_close(&in);
            return die("observer input lost");
        }
        if (rc > 0) {
            const char *edge = event.edge == K3_PRESS ? "PRESS" :
                               event.edge == K3_RELEASE ? "RELEASE" : "REPEAT";
            printf("code=%" PRIu32 " edge=%s\n", event.key, edge);
            fflush(stdout);
            rows++;
        }
    }
    k3_input_close(&in);
    puts("observer_closed=1");
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--help") == 0) {
        usage(stdout);
        return 0;
    }
    if (argc == 6 && strcmp(argv[1], "--self-test") == 0 &&
        strcmp(argv[2], "--dir") == 0 && strcmp(argv[4], "--fbink") == 0)
        return self_test(argv[3], argv[5]);
    if (argc == 2 && strcmp(argv[1], "--devices") == 0)
        return devices();
    if (argc == 3 && strcmp(argv[1], "--check-map") == 0) {
        uint32_t map[K3_KEY_CAPACITY];
        if (k3_map_load(argv[2], map) != 0)
            return die("keymap validation");
        puts("keymap_syntax=ok\nkeymap_device_validation=NOT_TESTED");
        return 0;
    }
    if ((argc == 3 || argc == 4) && strcmp(argv[1], "--observe") == 0) {
        char *end;
        unsigned long seconds = 8;
        if (argc == 4) {
            const char *p;
            for (p = argv[3]; *p; p++)
                if (*p < '0' || *p > '9') {
                    usage(stderr);
                    return 2;
                }
            if (p == argv[3]) {
                usage(stderr);
                return 2;
            }
            errno = 0;
            seconds = strtoul(argv[3], &end, 10);
            if (errno || *end || seconds < 1 || seconds > 30) {
                usage(stderr);
                return 2;
            }
        }
        return observe(argv[2], (unsigned)seconds);
    }
    usage(stderr);
    return 2;
}
