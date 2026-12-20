#ifndef TELEGRAPH_LAB_H
#define TELEGRAPH_LAB_H

enum lab_scene { EDIT, PHOTO, LIGHT, INK };
enum lab_patch { NONE, FIELD, PICTURE, STRIP, FULL, QUIT };
enum lab_action { INC=1, DEC, SEND, NEXT, ERASE, REDRAW, RESET, EXIT };

struct lab {
    enum lab_scene scene;
    unsigned size, picker, error;
    char code[4];
};
void lab_init(struct lab *);
enum lab_patch lab_apply(struct lab *, unsigned action);
char lab_char(unsigned picker);
#endif
