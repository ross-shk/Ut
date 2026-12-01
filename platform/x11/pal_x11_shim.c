#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/time.h>
#include <X11/Xlib.h>

typedef struct {
    Display *display;
    Window window;
    int width;
    int height;
    char *title;
} xwin_t;

static Display *xdisplay = NULL;

static int desc_len(const void *desc) {
    if (desc == NULL) return 0;
    return *(const int *)desc;
}

static const char *desc_data(const void *desc) {
    if (desc == NULL) return "";
    return (const char *)desc + 4;
}

static char *desc_to_c(const void *desc) {
    int len = desc_len(desc);
    char *buf = (char *)malloc((size_t)len + 1);
    if (buf == NULL) return NULL;
    memcpy(buf, desc_data(desc), (size_t)len);
    buf[len] = 0;
    return buf;
}

int palx_init(void) {
    if (xdisplay == NULL) xdisplay = XOpenDisplay(NULL);
    return 0;
}

void *palx_create_window(const void *title_desc, int width, int height, int flags) {
    (void)flags;
    xwin_t *w = (xwin_t *)calloc(1, sizeof(xwin_t));
    if (w == NULL) return NULL;
    w->width = width;
    w->height = height;
    w->title = desc_to_c(title_desc);
    if (xdisplay == NULL) xdisplay = XOpenDisplay(NULL);
    w->display = xdisplay;
    if (xdisplay != NULL) {
        int screen = DefaultScreen(xdisplay);
        Window root = RootWindow(xdisplay, screen);
        w->window = XCreateSimpleWindow(xdisplay, root, 10, 10, (unsigned int)width,
            (unsigned int)height, 1, BlackPixel(xdisplay, screen),
            WhitePixel(xdisplay, screen));
        if (w->title != NULL) XStoreName(xdisplay, w->window, w->title);
        XSelectInput(xdisplay, w->window, ExposureMask | KeyPressMask |
            ButtonPressMask | StructureNotifyMask);
    }
    return w;
}

void palx_show_window(void *p) {
    xwin_t *w = (xwin_t *)p;
    if (w == NULL || w->display == NULL || w->window == 0) return;
    XMapWindow(w->display, w->window);
    XFlush(w->display);
}

void palx_hide_window(void *p) {
    xwin_t *w = (xwin_t *)p;
    if (w == NULL || w->display == NULL || w->window == 0) return;
    XUnmapWindow(w->display, w->window);
    XFlush(w->display);
}

void palx_set_title(void *p, const void *title_desc) {
    xwin_t *w = (xwin_t *)p;
    if (w == NULL) return;
    free(w->title);
    w->title = desc_to_c(title_desc);
    if (w->display != NULL && w->window != 0 && w->title != NULL)
        XStoreName(w->display, w->window, w->title);
}

void palx_present(void *pixels, int width, int height, int stride, void *p) {
    xwin_t *w = (xwin_t *)p;
    XImage *image;
    if (w == NULL || w->display == NULL || w->window == 0 || pixels == NULL ||
        width <= 0 || height <= 0 || stride < width) return;
    image = XCreateImage(w->display, DefaultVisual(w->display, DefaultScreen(w->display)),
        24, ZPixmap, 0, (char *)pixels, (unsigned int)width, (unsigned int)height, 32,
        stride * 4);
    if (image == NULL) return;
    XPutImage(w->display, w->window, DefaultGC(w->display, DefaultScreen(w->display)),
        image, 0, 0, 0, 0, (unsigned int)width, (unsigned int)height);
    XFlush(w->display);
}

int palx_poll_event(void *event_ptr) {
    (void)event_ptr;
    return 0;
}

int palx_wait_event(void *event_ptr, int timeout) {
    (void)event_ptr;
    if (timeout > 0) usleep((useconds_t)timeout * 1000);
    return 0;
}

long long palx_now_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (long long)tv.tv_sec * 1000LL + (long long)tv.tv_usec / 1000LL;
}

void palx_quit(void) {
}

void palx_destroy_window(void *p) {
    xwin_t *w = (xwin_t *)p;
    if (w == NULL) return;
    if (w->display != NULL && w->window != 0) XDestroyWindow(w->display, w->window);
    free(w->title);
    free(w);
}

int palx_text_measure(const void *text_desc, int size) {
    (void)size;
    return desc_len(text_desc) * 8;
}

void palx_text_draw(void *pixels, int width, int height, int stride,
    const void *text_desc, int x, int y) {
    (void)pixels; (void)width; (void)height; (void)stride;
    (void)text_desc; (void)x; (void)y;
}
