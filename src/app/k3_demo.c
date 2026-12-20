#define _POSIX_C_SOURCE 200809L
#include "../core/m1.h"
#include "../platform/k3/platform.h"
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <errno.h>

static volatile sig_atomic_t stopping;
static void stop_signal(int sig) { (void)sig; stopping = 1; }

static long remaining(const struct timespec *end) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return -1;
    return (long)(end->tv_sec-now.tv_sec)*1000L + (end->tv_nsec-now.tv_nsec)/1000000L;
}
/* Refresh can queue events. Drop all of them, and disarm until no mapped key is held. */
static int resync(struct k3_input *in, struct m1 *state) {
    unsigned n;
    struct k3_event event;
    memset(state->down, 0, sizeof state->down);
    for (n = 0; n < 256; ++n) {
        int result = k3_input_read(in, &event, 0);
        if (result < 0) return -1;
        if (!result) return k3_input_any_held(in);
    }
    errno = EOVERFLOW;
    return -1;
}
int main(int argc, char **argv) {
    struct k3_input input;
    struct m1 state;
    struct sigaction act;
    struct timespec end;
    const char *dev = NULL, *map = NULL, *fbink = NULL, *pages = NULL;
    long seconds = 120;
    int i, rc = 1, repaint = 1, ready = 0;
    char image[1024];
    for (i = 1; i + 1 < argc; i += 2) {
        if (!strcmp(argv[i], "--event")) dev = argv[i+1];
        else if (!strcmp(argv[i], "--map")) map = argv[i+1];
        else if (!strcmp(argv[i], "--fbink")) fbink = argv[i+1];
        else if (!strcmp(argv[i], "--pages")) pages = argv[i+1];
        else if (!strcmp(argv[i], "--seconds")) {
            char *tail; errno = 0; seconds = strtol(argv[i+1], &tail, 10);
            if (errno || *tail || seconds < 1 || seconds > 600) goto usage;
        } else goto usage;
    }
    if (i != argc || !dev || !map || !fbink || !pages ||
        dev[0] != '/' || map[0] != '/' || fbink[0] != '/' || pages[0] != '/') goto usage;
    if (!m1_check_pages(pages)) return 2;
    memset(&act, 0, sizeof act); act.sa_handler = stop_signal; sigemptyset(&act.sa_mask);
    if (sigaction(SIGINT,&act,NULL) || sigaction(SIGTERM,&act,NULL) ||
        clock_gettime(CLOCK_MONOTONIC,&end)) { perror("initialize"); return 2; }
    end.tv_sec += seconds;
    if (k3_input_open(&input,dev,map)) { perror("input open"); return 2; }
    m1_init(&state);
    while (!stopping) {
        struct k3_event ev;
        long left = remaining(&end);
        int read_status, moved, held;
        if (left < 0) { fputs("session deadline or clock error\n",stderr); rc = 124; break; }
        if (!left) { rc = 124; break; }
        if (repaint) {
            unsigned draw_wait = left > 3000 ? 3000U : (unsigned)left;
            if (!m1_page_path(image,sizeof image,pages,m1_page(&state)) ||
                k3_display_draw(fbink,image,draw_wait)) { perror("display"); break; }
            held = resync(&input,&state);
            if (held < 0) { perror("input resync"); break; }
            ready = !held; repaint = 0;
            printf("page=%s commits=%u\n",m1_page(&state),m1_commits(&state)); fflush(stdout);
            continue;
        }
        read_status = k3_input_read(&input,&ev,left > 150 ? 150 : (int)left);
        if (read_status < 0) { if (stopping) break; perror("input"); break; }
        if (!ready) {
            if (read_status && ev.edge != M1_RELEASE) continue;
            held = resync(&input,&state);
            if (held < 0) { perror("input held"); break; }
            ready = !held;
            continue;
        }
        if (!read_status || stopping) continue;
        moved = m1_event(&state,ev.action,ev.edge,ev.key);
        if (moved == 2) { rc = 0; break; }
        repaint = moved == 1;
    }
    if (stopping) rc = 130;
    k3_input_close(&input);
    return rc;
usage:
    fputs("usage: page-demo --event ABS --map ABS --fbink ABS --pages ABS [--seconds 1..600]\n",stderr);
    return 2;
}
