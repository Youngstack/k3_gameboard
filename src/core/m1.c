#include "m1.h"

#include <stdio.h>
#include <string.h>
static const char *const pages[] = {"call", "selected-a", "selected-b", "confirmed-a",
                                   "confirmed-b", "archive-1", "archive-2"};
static const char *const names[] = {"SELECT_A","SELECT_B","CONFIRM","NEXT","PREV",
                                   "ARCHIVE","BACK","EXIT","RESUME"};
void m1_init(struct m1 *s) { memset(s, 0, sizeof *s); }
const char *m1_page(const struct m1 *s) {
    unsigned i = s->archive ? s->archive + 4 : s->confirmed ? s->confirmed + 2 : s->selected;
    return pages[i];
}
unsigned m1_commits(const struct m1 *s) { return s->confirmed ? 1U : 0U; }
int m1_action_from_name(const char *s) {
    size_t i;
    for (i = 0; i < sizeof names / sizeof names[0]; ++i)
        if (!strcmp(s, names[i])) return (int)i + 1;
    return 0;
}
int m1_event(struct m1 *s, unsigned action, unsigned edge, unsigned key) {
    const char *previous = m1_page(s);
    if (s->exited || key >= M1_KEYS) return 0;
    if (edge == M1_RELEASE) { s->down[key] = 0; return 0; }
    if (edge != M1_PRESS || s->down[key]) return 0;
    s->down[key] = 1;
    if (s->busy) return 0;
    if (action == M1_EXIT) { s->exited = 1; return 2; }
    if (action == M1_RESUME) return 0;
    if (s->archive) {
        if (action == M1_BACK) s->archive = 0;
        else if (action == M1_NEXT && s->archive == 1) s->archive = 2;
        else if (action == M1_PREV && s->archive == 2) s->archive = 1;
    } else if (action == M1_ARCHIVE) {
        s->archive = 1;
    } else if (!s->confirmed) {
        if (action == M1_SELECT_A || action == M1_SELECT_B) s->selected = action;
        else if (action == M1_BACK) s->selected = 0;
        else if (action == M1_CONFIRM && s->selected) s->confirmed = s->selected;
    }
    return previous != m1_page(s);
}
int m1_page_path(char *buf, size_t n, const char *dir, const char *page) {
    int len = snprintf(buf, n, "%s/%s.pgm", dir, page);
    return len >= 0 && (size_t)len < n;
}
int m1_check_pages(const char *dir) {
    size_t i;
    for (i = 0; i < sizeof pages / sizeof *pages; ++i) {
        char path[1024], head[15];
        FILE *f;
        int good;
        if (!m1_page_path(path, sizeof path, dir, pages[i]) || !(f = fopen(path, "rb"))) {
            fprintf(stderr, "page missing or inaccessible: %s\n", pages[i]); return 0;
        }
        good = fread(head, 1, sizeof head, f) == sizeof head &&
            !memcmp(head, "P5\n600 800\n255\n", sizeof head) &&
            fseek(f, 0, SEEK_END) == 0 && ftell(f) == 480015L;
        if (fclose(f)) good = 0;
        if (!good) { fprintf(stderr, "invalid page P5/600x800: %s\n", pages[i]); return 0; }
    }
    return 1;
}
