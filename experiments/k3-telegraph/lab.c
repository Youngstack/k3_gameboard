#include "lab.h"
#include <string.h>

static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
#define COUNT ((unsigned)(sizeof alphabet - 1))

char lab_char(unsigned picker) { return alphabet[picker % COUNT]; }
void lab_init(struct lab *s) { memset(s, 0, sizeof *s); }

enum lab_patch lab_apply(struct lab *s, unsigned a)
{
    if (a == EXIT) return QUIT;
    if (a == REDRAW) return FULL;
    if (a == RESET) {
        lab_init(s);
        return FULL;
    }
    if (s->scene != EDIT) {
        if (s->scene == PHOTO && a == INC) {
            s->scene = LIGHT;
            return STRIP;
        }
        if ((s->scene == PHOTO && (a == DEC || a == NEXT || a == SEND)) ||
            (s->scene == LIGHT && (a == INC || a == DEC || a == NEXT || a == SEND))) {
            s->scene = INK;
            return STRIP;
        }
        return NONE;
    }
    if (a == INC || a == DEC) {
        if (s->size == 3) return NONE;
        s->picker = (s->picker + (a == INC ? 1U : COUNT - 1U)) % COUNT;
    } else if (a == NEXT) {
        if (s->size == 3) return NONE;
        s->code[s->size++] = lab_char(s->picker);
        s->picker = 0;
    } else if (a == ERASE) {
        if (!s->size) return NONE;
        s->code[--s->size] = '\0';
        s->picker = 0;
    } else if (a == SEND) {
        if (s->size == 3 && !strcmp(s->code, "B9A")) {
            s->error = 0;
            s->scene = PHOTO;
            return PICTURE;
        }
        s->error = s->size == 3 ? 2 : 1;
        return FIELD;
    } else return NONE;
    s->error = 0;
    return FIELD;
}
