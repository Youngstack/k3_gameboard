#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static volatile sig_atomic_t quit;
static void handler(int sig) { (void)sig; quit = 1; }

int main(int argc, char **argv)
{
    if (argc != 11 || strcmp(argv[1], "--event") || strcmp(argv[3], "--map") ||
        strcmp(argv[5], "--fbink") || strcmp(argv[7], "--pages") ||
        strcmp(argv[9], "--seconds"))
        return 9;
    if (strstr(argv[4], "normal")) {
        puts("normal");
        return 0;
    }
    if (strstr(argv[4], "fault")) {
        raise(SIGABRT);
        return 8;
    }
    if (strstr(argv[4], "watchdog")) {
        /* Never exits on TERM, exercises watchdog's bounded KILL fallback. */
        signal(SIGTERM, SIG_IGN);
        for (;;)
            pause();
    }
    signal(SIGTERM, handler);
    while (!quit)
        sleep(1);
    puts("manual_exit");
    return 0;
}
