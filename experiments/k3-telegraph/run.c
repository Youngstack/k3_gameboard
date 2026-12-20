#define _GNU_SOURCE
#include "lab.h"
#include "platform/k3/platform.h"
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

enum { WIDTH=600, HEIGHT=800, GW=24, GH=32, ATLAS_W=96*GW };
struct rect { unsigned x, y, w, h; };
static const struct rect regions[] = {
    {0,0,0,0}, {30,208,540,84}, {30,348,540,292}, {30,700,540,70}, {0,0,600,800}
};
static unsigned char canvas[WIDTH*HEIGHT], base[sizeof canvas], atlas[ATLAS_W*GH];
static unsigned char photo[540*292];
static volatile sig_atomic_t stopped;

static void stop_signal(int sig) { (void)sig; stopped = 1; }

static int read_asset(const char *dir, const char *name, unsigned w, unsigned h,
                      unsigned char *dst)
{
    char path[1024], header[64], actual[64];
    int n = snprintf(path, sizeof path, "%s/%s.pgm", dir, name);
    FILE *f;
    if (n < 0 || (size_t)n >= sizeof path) { errno = ENAMETOOLONG; return -1; }
    f = fopen(path, "rb");
    if (!f) return -1;
    (void)snprintf(header, sizeof header, "P5\n%u %u\n255\n", w, h);
    n = (int)strlen(header);
    if (fread(actual, 1, (size_t)n, f) != (size_t)n ||
        memcmp(header, actual, (size_t)n) || fread(dst, 1, w*h, f) != w*h ||
        fgetc(f) != EOF || ferror(f)) {
        fclose(f); errno = EINVAL; return -1;
    }
    return fclose(f);
}

static void label(unsigned x, unsigned y, const char *s, unsigned ink)
{
    for (; *s; ++s, x += GW) {
        unsigned c = (unsigned char)*s, i, j;
        if (c < 32 || c > 126 || x+GW > WIDTH || y+GH > HEIGHT) return;
        for (j = 0; j < GH; ++j)
            for (i = 0; i < GW; ++i) {
                unsigned gray = atlas[j*ATLAS_W+(c-32)*GW+i];
                unsigned mixed = gray + (255U-gray)*ink/255U;
                canvas[(y+j)*WIDTH+x+i] = (unsigned char)((mixed+8)/17*17);
            }
    }
}

static void compose(const struct lab *s)
{
    unsigned row;
    const struct rect pic = regions[PICTURE];
    char field[24];
    (void)snprintf(field, sizeof field, "[%c][%c][%c]  PICK:%c",
        s->size > 0 ? s->code[0] : '_', s->size > 1 ? s->code[1] : '_',
        s->size > 2 ? s->code[2] : '_', s->size == 3 ? '-' : lab_char(s->picker));
    memcpy(canvas, base, sizeof canvas);
    label(36, 212, field, 0);
    if (s->error) label(36, 251, s->error == 1 ? "NEED 3 CHARACTERS" : "CODE NOT MATCHED", 0);
    if (s->scene != EDIT)
        for (row = 0; row < pic.h; ++row)
            memcpy(canvas+(pic.y+row)*WIDTH+pic.x, photo+row*pic.w, pic.w);
    if (s->scene >= LIGHT)
        label(40, 718, "MESSAGE RECEIVED.", s->scene == LIGHT ? 170U : 0U);
}

static int save_rect(const char *path, struct rect r)
{
    unsigned row;
    int failed = 0;
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    if (fprintf(f, "P5\n%u %u\n255\n",r.w,r.h) < 0) failed = 1;
    for (row = 0; row < r.h && !failed; ++row)
        if (fwrite(canvas+(r.y+row)*WIDTH+r.x, 1, r.w, f) != r.w) failed = 1;
    if (fclose(f) || failed) { errno = EIO; return -1; }
    return 0;
}

struct runner { const char *fbink, *file; int64_t deadline; int full_only; };

static unsigned budget(const struct runner *r)
{
    int64_t now = k3_now_ms(), left;
    if (now < 0 || stopped) return 0;
    left = r->deadline - now;
    return left <= 0 ? 0 : left > 2500 ? 2500U : (unsigned)left;
}

static int paint(struct runner *r, const struct lab *s, enum lab_patch p)
{
    static const char *names[] = {"none","field","picture","strip","full"};
    unsigned ms;
    struct rect area;
    if (r->full_only) p = FULL;
    compose(s);
    area = regions[p];
    if (save_rect(r->file, area)) return -1;
    if (r->fbink) {
        if (!(ms = budget(r))) { errno = ETIMEDOUT; return -1; }
        if (p == FULL) {
            if (k3_display_draw(r->fbink, r->file, ms)) return -1;
        } else if (k3_display_patch(r->fbink, r->file, area.x, area.y, ms)) {
            fprintf(stderr,"patch=%s failed; switching to full-only\n",names[p]);
            r->full_only = 1;
            return paint(r,s,FULL);
        }
    }
    printf("update=%s scene=%d count=%u error=%u\n", names[p], (int)s->scene, s->size, s->error);
    fflush(stdout);
    return 0;
}

static int idle(struct k3_input *i)
{
    unsigned n;
    for (n=0; n<256; ++n) {
        struct k3_event ev;
        int ret = k3_input_read(i, &ev, 0);
        if (ret < 0) return -1;
        if (!ret) return k3_input_any_held(i);
    }
    errno = EOVERFLOW;
    return -1;
}

static int device_loop(struct runner *r, struct lab *s, const char *dev, const char *map)
{
    struct k3_input in;
    int held, status=1;
    if (k3_input_open(&in,dev,map)) return -1;
    if (paint(r,s,FULL) || (held=idle(&in)) < 0) goto done;
    while (!stopped) {
        struct k3_event ev;
        int got;
        enum lab_patch p;
        unsigned ms=budget(r);
        if (!ms) { status=124; break; }
        got=k3_input_read(&in,&ev,ms > 100 ? 100 : (int)ms);
        if (got < 0) goto done;
        if (stopped) break;
        if (held) {
            if ((!got || ev.edge == K3_RELEASE) && (held=idle(&in)) < 0) goto done;
            continue;
        }
        if (!got || ev.edge != K3_PRESS || !ev.action) continue;
        p=lab_apply(s,ev.action);
        if (p == QUIT) { status=0; break; }
        if (p != NONE && (paint(r,s,p) || (held=idle(&in)) < 0)) goto done;
        /* Even no-op presses must be released before another action. */
        if (p == NONE) held=1;
    }
done:
    k3_input_close(&in);
    if (stopped) return 130;
    return status == 1 ? -1 : status;
}

/* Deterministic host entry point: one K3-normalized action per line. */
static int script_loop(struct runner *r, struct lab *s)
{
    static const char *keys[]={"","A","B","OK","NEXT","PREV","FULL","BACK","EXIT"};
    char line[32];
    if (paint(r,s,FULL)) return -1;
    while (!stopped && fgets(line,sizeof line,stdin)) {
        unsigned a;
        enum lab_patch p;
        line[strcspn(line,"\r\n")]=0;
        for (a=1; a<=8 && strcmp(line,keys[a]); ++a) {}
        if (a>8) { errno=EINVAL; return -1; }
        p=lab_apply(s,a);
        if (p == QUIT) return 0;
        if (p != NONE && paint(r,s,p)) return -1;
    }
    return stopped ? 130 : ferror(stdin) ? -1 : 0;
}

int main(int argc, char **argv)
{
    struct lab state;
    struct sigaction sa;
    struct runner r={0};
    char dir[]="/tmp/dianxi-telegraph.XXXXXX", image[sizeof dir + 12];
    const char *pages=NULL, *dev=NULL, *map=NULL, *force;
    long seconds=120;
    int i, rc, script=0;
    for (i=1; i<argc; ++i) {
        const char *arg=argv[i], *v;
        if (!strcmp(arg,"--script") && !script) { script=1; continue; }
        if (++i >= argc) goto usage;
        v=argv[i];
        if (!strcmp(arg,"--pages") && !pages) pages=v;
        else if (!strcmp(arg,"--fbink") && !r.fbink) r.fbink=v;
        else if (!strcmp(arg,"--event") && !dev) dev=v;
        else if (!strcmp(arg,"--map") && !map) map=v;
        else if (!strcmp(arg,"--seconds")) {
            char *tail;
            errno=0; seconds=strtol(v,&tail,10);
            if (errno || *tail || seconds<1 || seconds>600) goto usage;
        } else goto usage;
    }
    if (!pages || (r.fbink && r.fbink[0]!='/') ||
        (script ? dev || map : !dev || !map || !r.fbink || pages[0]!='/' || map[0]!='/')) goto usage;
    force=getenv("DIANXI_LAB_FULL");
    r.full_only=force && !strcmp(force,"1");
    if (read_asset(pages,"base",WIDTH,HEIGHT,base) ||
        read_asset(pages,"glyphs",ATLAS_W,GH,atlas) ||
        read_asset(pages,"photo",540,292,photo)) { perror("lab assets"); return 2; }
    memset(&sa,0,sizeof sa); sa.sa_handler=stop_signal; sigemptyset(&sa.sa_mask);
    if (sigaction(SIGINT,&sa,NULL) || sigaction(SIGTERM,&sa,NULL) ||
        sigaction(SIGHUP,&sa,NULL) || (r.deadline=k3_now_ms())<0 || !mkdtemp(dir)) {
        perror("lab initialization"); return 2;
    }
    r.deadline+=seconds*1000;
    (void)snprintf(image,sizeof image,"%s/frame.pgm",dir);
    r.file=image;
    lab_init(&state);
    rc=script ? script_loop(&r,&state) : device_loop(&r,&state,dev,map);
    if (rc < 0) { perror("telegraph lab"); rc=1; }
    (void)unlink(image);
    (void)rmdir(dir);
    return rc;
usage:
    fputs("telegraph-lab --pages DIR [--script | --event DEV --map MAP --fbink FBINK] [--seconds N]\n",stderr);
    return 2;
}
