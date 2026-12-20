#ifndef DIANXI_M1_H
#define DIANXI_M1_H
#include <stddef.h>
#define M1_KEYS 768
enum m1_action { M1_NONE, M1_SELECT_A, M1_SELECT_B, M1_CONFIRM, M1_NEXT, M1_PREV,
                 M1_ARCHIVE, M1_BACK, M1_EXIT, M1_RESUME };
enum m1_edge { M1_PRESS = 1, M1_RELEASE, M1_REPEAT };
struct m1 {
    unsigned selected, confirmed, archive, exited, busy;
    unsigned char down[M1_KEYS];
};
void m1_init(struct m1 *s);
/* Returns 1 if a new page must be drawn, 0 for no visual change, 2 for exit. */
int m1_event(struct m1 *s, unsigned action, unsigned edge, unsigned key);
const char *m1_page(const struct m1 *s);
unsigned m1_commits(const struct m1 *s);
int m1_action_from_name(const char *s);
int m1_page_path(char *buf, size_t n, const char *dir, const char *page);
int m1_check_pages(const char *dir);
#endif
