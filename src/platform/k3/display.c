#define _GNU_SOURCE
#include "platform.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int64_t k3_now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0)
        return -1;
    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int is_absolute_regular(const char *path)
{
    struct stat st;
    if (!path || path[0] != '/') {
        errno = EINVAL;
        return -1;
    }
    if (stat(path, &st) != 0)
        return -1;
    if (!S_ISREG(st.st_mode)) {
        errno = EINVAL;
        return -1;
    }
    return 0;
}

static int stop_child(pid_t child, int reason)
{
    int status;
    /* Child is not yet reaped and its PID cannot have been reused. */
    (void)kill(-child, SIGKILL);
    (void)kill(child, SIGKILL); /* Covers the fork/setpgid startup window. */
    while (waitpid(child, &status, 0) < 0 && errno == EINTR)
        ;
    errno = reason;
    return -1;
}

static int run_fbink(const char *fbink, const char *image, unsigned timeout_ms,
                     const char *offset)
{
    int64_t start;
    pid_t child, parent;
    if (timeout_ms == 0 || timeout_ms > 15000U) {
        errno = EINVAL;
        return -1;
    }
    if (is_absolute_regular(fbink) != 0 || access(fbink, X_OK) != 0 ||
        (image && is_absolute_regular(image) != 0))
        return -1;
    start = k3_now_ms();
    if (start < 0)
        return -1;
    parent = getpid();
    child = fork();
    if (child < 0)
        return -1;
    if (child == 0) {
        /* Preserve safety even if the demo is killed before its cleanup runs. */
        if (setpgid(0, 0) != 0 || prctl(PR_SET_PDEATHSIG, SIGKILL, 0, 0, 0) != 0 ||
            getppid() != parent)
            _exit(126);
        if (image && offset) {
            execl(fbink, fbink, "-g", offset, "-i", image, (char *)NULL);
        } else if (image) {
            execl(fbink, fbink, "-f", "-i", image, (char *)NULL);
        } else {
            int nullfd = open("/dev/null", O_WRONLY);
            if (nullfd < 0)
                _exit(126);
            if (dup2(nullfd, STDOUT_FILENO) < 0)
                _exit(126);
            if (nullfd != STDOUT_FILENO)
                close(nullfd);
            execl(fbink, fbink, "--help", (char *)NULL);
        }
        _exit(127);
    }
    (void)setpgid(child, child);
    for (;;) {
        int status;
        pid_t r = waitpid(child, &status, WNOHANG);
        int64_t now;
        struct timespec nap = {0, 10000000};
        if (r == child) {
            if (WIFEXITED(status) && WEXITSTATUS(status) == 0)
                return 0;
            errno = WIFEXITED(status) && WEXITSTATUS(status) == 127 ? ENOEXEC : EIO;
            return -1;
        }
        if (r < 0) {
            int reason = errno;
            if (reason == ECHILD) /* No child remains to kill. */
                return -1;
            return stop_child(child, reason);
        }
        now = k3_now_ms();
        if (now < 0)
            return stop_child(child, errno);
        if (now - start >= timeout_ms)
            return stop_child(child, ETIMEDOUT);
        if (nanosleep(&nap, NULL) != 0)
            return stop_child(child, errno);
    }
}

int k3_display_draw(const char *fbink, const char *image, unsigned timeout_ms)
{
    if (!image) {
        errno = EINVAL;
        return -1;
    }
    return run_fbink(fbink, image, timeout_ms, NULL);
}

int k3_display_check(const char *fbink, unsigned timeout_ms)
{
    return run_fbink(fbink, NULL, timeout_ms, NULL);
}

int k3_display_patch(const char *fbink, const char *image,
                     unsigned x, unsigned y, unsigned timeout_ms)
{
    char offset[32];
    if (!image || x >= 600 || y >= 800) {
        errno = EINVAL;
        return -1;
    }
    (void)snprintf(offset, sizeof offset, "x=%u,y=%u", x, y);
    return run_fbink(fbink, image, timeout_ms, offset);
}
