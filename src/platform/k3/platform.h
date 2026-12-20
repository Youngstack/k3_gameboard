#ifndef DIANXI_K3_PLATFORM_H
#define DIANXI_K3_PLATFORM_H

#include <stdint.h>

#define K3_KEY_CAPACITY 768
enum k3_edge { K3_PRESS = 1, K3_RELEASE = 2, K3_REPEAT = 3 };

struct k3_input {
    int fd;
    uint32_t action_by_code[K3_KEY_CAPACITY];
};

struct k3_event {
    unsigned action; /* 0 means unmapped or reserved. */
    unsigned edge;   /* enum k3_edge; Linux autorepeat is never a press. */
    uint32_t key;
};

/* Absolute paths, regular keymap, non-grabbing evdev; map codes must be supported
 * by the selected device. No implicit/candidate keymap. */
int k3_input_open(struct k3_input *in, const char *event_path, const char *map_path);
/* Wait up to timeout_ms; zero is a non-blocking poll. 1 event, 0 no event, -1 errno. */
int k3_input_read(struct k3_input *in, struct k3_event *out, int timeout_ms);
/* A mapped key is physically down (1), all up (0), or not provable (-1). */
int k3_input_any_held(struct k3_input *in);
void k3_input_close(struct k3_input *in);
int k3_map_load(const char *path, uint32_t dest[K3_KEY_CAPACITY]);
int k3_event_open_readonly(const char *path);

int k3_display_draw(const char *absolute_fbink, const char *absolute_pgm, unsigned timeout_ms);
/* Caller supplies a cropped image wholly within the portrait viewport. */
int k3_display_patch(const char *absolute_fbink, const char *absolute_pgm,
                     unsigned x, unsigned y, unsigned timeout_ms);
int k3_display_check(const char *absolute_fbink, unsigned timeout_ms);
int64_t k3_now_ms(void);

#endif
