#include "../core/m1.h"
#include <stdio.h>
#include <string.h>

static void state(const struct m1 *s) {
    printf("page=%s commits=%u\n", m1_page(s), m1_commits(s)); fflush(stdout);
}
int main(int argc, char **argv) {
    struct m1 s;
    const char *pages = "dist/proofs", *script = NULL;
    FILE *in = stdin;
    char line[160];
    int i, rc = 0;
    for (i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--pages") && i + 1 < argc) pages = argv[++i];
        else if (!strcmp(argv[i], "--script") && i + 1 < argc) script = argv[++i];
        else { fputs("usage: page-demo [--pages DIR] [--script FILE]\n", stderr); return 2; }
    }
    if (!m1_check_pages(pages)) return 2;
    if (script && !(in = fopen(script,"r"))) { perror("script"); return 2; }
    m1_init(&s); state(&s);
    while (fgets(line, sizeof line, in)) {
        char word[32], edge_name[16], extra;
        int n, a, edge = M1_PRESS;
        if (!strchr(line, '\n') && !feof(in)) { rc = 2; break; }
        if (line[strspn(line, " \t\r\n")] == '#') continue;
        n = sscanf(line, "%31s %15s %c", word, edge_name, &extra);
        if (n <= 0) continue;
        if (n > 2) { rc = 2; break; }
        if (!strcmp(word, "BUSY_ON") || !strcmp(word, "BUSY_OFF")) {
            if (n != 1) { rc = 2; break; }
            s.busy = !strcmp(word, "BUSY_ON"); state(&s); continue;
        }
        a = m1_action_from_name(word);
        if (!a) { rc = 2; break; }
        if (n == 2) {
            if (!strcmp(edge_name, "release")) edge = M1_RELEASE;
            else if (!strcmp(edge_name, "repeat")) edge = M1_REPEAT;
            else if (strcmp(edge_name, "press")) { rc = 2; break; }
        }
        m1_event(&s, (unsigned)a, (unsigned)edge, (unsigned)a);
        if (n == 1) m1_event(&s, (unsigned)a, M1_RELEASE, (unsigned)a);
        state(&s);
        if (s.exited) break;
    }
    if (ferror(in)) rc = 2;
    if (in != stdin && fclose(in)) rc = 2;
    if (rc) fputs("invalid replay event or input error\n", stderr);
    return rc;
}
