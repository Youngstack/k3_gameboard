#define _GNU_SOURCE
#include "platform.h"

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/input.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

#ifndef SYN_DROPPED
#define SYN_DROPPED 3
#endif

#define EV_BITS(n) (((n) + CHAR_BIT - 1U) / CHAR_BIT)

static int bit_set(const unsigned char *bits, unsigned bit)
{
    return (bits[bit / CHAR_BIT] & (1U << (bit % CHAR_BIT))) != 0;
}

static int reserved(unsigned code)
{
    /* Linux input codes that must never become gameplay (including power/wake). */
    return code == 0U || code == 102U || code == 116U || code == 142U ||
           code == 143U || code == 152U || code == 205U || code == 236U || code == 356U;
}

static int event_path_ok(const char *path)
{
    const char *prefix = "/dev/input/event";
    const char *p;
    if (!path || strncmp(path, prefix, strlen(prefix)))
        return 0;
    p = path + strlen(prefix);
    if (!*p)
        return 0;
    for (; *p; p++)
        if (*p < '0' || *p > '9')
            return 0;
    return 1;
}

int k3_event_open_readonly(const char *path)
{
    int fd;
    struct stat st;
    if (!event_path_ok(path)) {
        errno = EINVAL;
        return -1;
    }
    fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0)
        return -1;
    if (fstat(fd, &st) != 0 || fcntl(fd, F_SETFD, FD_CLOEXEC) != 0) {
        int saved = errno;
        close(fd);
        errno = saved;
        return -1;
    }
    if (!S_ISCHR(st.st_mode)) {
        close(fd);
        errno = ENODEV;
        return -1;
    }
    return fd;
}

int k3_map_load(const char *path, uint32_t dest[K3_KEY_CAPACITY])
{
    FILE *fp;
    int fd, rc = -1, error = EINVAL, ch;
    struct stat st;
    unsigned lines = 0, covered = 0;
    uint32_t map[K3_KEY_CAPACITY] = {0};
    if (!path || path[0] != '/' || !dest) {
        errno = EINVAL;
        return -1;
    }
    fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0)
        return -1;
    if (fstat(fd, &st) != 0) {
        error = errno;
        close(fd);
        errno = error;
        return -1;
    }
    if (!S_ISREG(st.st_mode) || st.st_size < 1 || st.st_size > 4096) {
        close(fd);
        errno = EINVAL;
        return -1;
    }
    fp = fdopen(fd, "r");
    if (!fp) {
        error = errno;
        close(fd);
        errno = error;
        return -1;
    }
    for (;;) {
        char line[96], *p, *end;
        unsigned long code, action;
        size_t len = 0;
        while ((ch = fgetc(fp)) != EOF && ch != '\n') {
            if (ch == '\0' || len == sizeof(line) - 1U)
                goto done;
            line[len++] = (char)ch;
        }
        if (ch == EOF && len == 0)
            break;
        if (++lines > 128)
            goto done;
        line[len] = '\0';
        p = line;
        while (isspace((unsigned char)*p))
            p++;
        if (!*p || *p == '#')
            continue;
        if (*p < '0' || *p > '9')
            goto done;
        errno = 0;
        code = strtoul(p, &end, 10);
        if (errno || code >= K3_KEY_CAPACITY || reserved((unsigned)code) ||
            !isspace((unsigned char)*end))
            goto done;
        for (p = end; isspace((unsigned char)*p); p++)
            ;
        if (*p < '0' || *p > '9')
            goto done;
        errno = 0;
        action = strtoul(p, &end, 10);
        if (errno || action < 1 || action > 8 || map[code] != 0)
            goto done;
        for (p = end; isspace((unsigned char)*p); p++)
            ;
        if (*p && !(p != end && *p == '#'))
            goto done;
        map[code] = (uint32_t)action;
        covered |= 1U << action;
    }
    if (ferror(fp))
        error = EIO;
    else if (covered == 0x1feU) {
        memcpy(dest, map, sizeof(map));
        rc = 0;
    }
done:
    fclose(fp);
    if (rc != 0)
        errno = error;
    return rc;
}

int k3_input_open(struct k3_input *in, const char *event_path, const char *map_path)
{
    unsigned char bits[EV_BITS(K3_KEY_CAPACITY)] = {0};
    unsigned code;
    if (!in) {
        errno = EINVAL;
        return -1;
    }
    in->fd = -1;
    if (k3_map_load(map_path, in->action_by_code) != 0)
        return -1;
    in->fd = k3_event_open_readonly(event_path);
    if (in->fd < 0)
        return -1;
    if (ioctl(in->fd, EVIOCGBIT(EV_KEY, sizeof(bits)), bits) < 0)
        goto fail;
    for (code = 0; code < K3_KEY_CAPACITY; code++) {
        if (in->action_by_code[code] && !bit_set(bits, code)) {
            errno = ENOTSUP;
            goto fail;
        }
    }
    return 0;
fail: {
        int saved = errno;
        k3_input_close(in);
        errno = saved;
        return -1;
    }
}

void k3_input_close(struct k3_input *in)
{
    if (in && in->fd >= 0) {
        close(in->fd);
        in->fd = -1;
    }
}

int k3_input_any_held(struct k3_input *in)
{
    unsigned char bits[EV_BITS(K3_KEY_CAPACITY)] = {0};
    unsigned code;
    if (!in || in->fd < 0) {
        errno = EBADF;
        return -1;
    }
    if (ioctl(in->fd, EVIOCGKEY(sizeof(bits)), bits) < 0)
        return -1;
    for (code = 0; code < K3_KEY_CAPACITY; code++)
        if (in->action_by_code[code] && bit_set(bits, code))
            return 1;
    return 0;
}

int k3_input_read(struct k3_input *in, struct k3_event *out, int timeout_ms)
{
    struct pollfd pfd;
    int64_t start, deadline;
    unsigned reads;
    if (!in || in->fd < 0 || !out || timeout_ms < 0 || timeout_ms > 10000) {
        errno = EINVAL;
        return -1;
    }
    start = k3_now_ms();
    if (start < 0)
        return -1;
    deadline = start + timeout_ms;
    pfd.fd = in->fd;
    pfd.events = POLLIN;
    for (reads = 0; reads < 512; reads++) {
        struct input_event raw;
        int timeout = 0;
        int polled;
        ssize_t n;
        if (timeout_ms) {
            int64_t now = k3_now_ms();
            if (now < 0)
                return -1;
            if (now >= deadline)
                return 0;
            timeout = (int)(deadline - now);
        }
        pfd.revents = 0;
        polled = poll(&pfd, 1, timeout);
        if (polled < 0)
            return -1;
        if (!polled)
            return 0;
        if ((pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) || !(pfd.revents & POLLIN)) {
            errno = ENODEV;
            return -1;
        }
        n = read(in->fd, &raw, sizeof(raw));
        if (n < 0) {
            if (errno == EAGAIN)
                continue;
            return -1;
        }
        if (n != (ssize_t)sizeof(raw)) {
            errno = n == 0 ? ENODEV : EIO;
            return -1;
        }
        if (raw.type == EV_SYN && raw.code == SYN_DROPPED) {
            errno = EOVERFLOW;
            return -1;
        }
        if (raw.type != EV_KEY || raw.value < 0 || raw.value > 2)
            continue;
        out->key = raw.code;
        out->action = raw.code < K3_KEY_CAPACITY && !reserved(raw.code) ? in->action_by_code[raw.code] : 0U;
        out->edge = raw.value == 0 ? K3_RELEASE : raw.value == 1 ? K3_PRESS : K3_REPEAT;
        return 1;
    }
    errno = EOVERFLOW;
    return -1;
}
