#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <dlfcn.h>
#include <sys/time.h>
#include <sys/select.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/Xatom.h>
#include <X11/keysym.h>

#define PAL_EVENT_PAINT 1
#define PAL_EVENT_QUIT 2
#define PAL_EVENT_RESIZE 3
#define PAL_EVENT_KEY 4
#define PAL_EVENT_MOUSE 5
#define PAL_EVENT_CLOSE 7

typedef struct xwin_t {
    Display *display;
    Window window;
    int width;
    int height;
    int destroying;
    char *title;
    unsigned char *pixels;
    int pixels_width;
    int pixels_height;
    struct xwin_t *next;
} xwin_t;

typedef struct pal_event {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
    struct pal_event *next;
} pal_event;

typedef struct {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
} pal_event_output;

static Display *xdisplay = NULL;
static Atom g_wm_protocols = 0;
static Atom g_wm_delete = 0;
static xwin_t *g_windows = NULL;
static pal_event *g_event_head = NULL;
static pal_event *g_event_tail = NULL;
static int g_quit = 0;
static int g_quit_reported = 0;
static XFontStruct *g_font = NULL;
static int g_font_tried = 0;

long long palx_now_ms(void);
static void blit_xwin(xwin_t *w, const unsigned char *src, int width, int height);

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

static void enqueue_event(int type, xwin_t *window,
        int x, int y, int key, int button) {
    pal_event *event;
    if (window != NULL && window->destroying) return;
    event = (pal_event *)calloc(1, sizeof(pal_event));
    if (event == NULL) return;
    event->type = type;
    event->window = window;
    event->x = x;
    event->y = y;
    event->key = key;
    event->button = button;
    if (g_event_tail == NULL) g_event_head = event;
    else g_event_tail->next = event;
    g_event_tail = event;
}

static int dequeue_event(void *event_ptr) {
    pal_event *event;
    pal_event_output *output;
    if (event_ptr == NULL || g_event_head == NULL) return 0;
    event = g_event_head;
    g_event_head = event->next;
    if (g_event_head == NULL) g_event_tail = NULL;
    output = (pal_event_output *)event_ptr;
    output->type = event->type;
    output->pad = 0;
    output->window = event->window;
    output->x = event->x;
    output->y = event->y;
    output->key = event->key;
    output->button = event->button;
    free(event);
    return 1;
}

static void purge_events_for_window(xwin_t *window) {
    pal_event *event = g_event_head;
    pal_event *previous = NULL;
    while (event != NULL) {
        pal_event *next = event->next;
        if (event->window == window) {
            free(event);
            if (previous == NULL) g_event_head = next;
            else previous->next = next;
            if (g_event_tail == event) g_event_tail = previous;
        } else {
            previous = event;
        }
        event = next;
    }
}

static xwin_t *find_window(Window xid) {
    xwin_t *w;
    if (xid == 0) return NULL;
    for (w = g_windows; w != NULL; w = w->next) {
        if (w->window == xid && !w->destroying) return w;
    }
    return NULL;
}

static int map_button(unsigned int button) {
    if (button == Button1) return 1;
    if (button == Button3) return 2;
    if (button == Button2) return 3;
    return 0;
}

static void enqueue_char_key(xwin_t *w, int code) {
    if (code == 127) code = 8;
    if ((code >= 32 && code < 127) || code == 8 || code == 13 || code == 27)
        enqueue_event(PAL_EVENT_KEY, w, 2, 0, code, 0);
}

static void handle_key_press(xwin_t *w, XKeyEvent *kev) {
    char buf[16];
    KeySym ksym = NoSymbol;
    int n = XLookupString(kev, buf, (int)sizeof(buf), &ksym, NULL);
    int i;
    if (n > 0) {
        for (i = 0; i < n; ++i) enqueue_char_key(w, (unsigned char)buf[i]);
        return;
    }
    if (ksym == XK_Escape) enqueue_char_key(w, 27);
    else if (ksym == XK_Return || ksym == XK_KP_Enter) enqueue_char_key(w, 13);
    else if (ksym == XK_BackSpace) enqueue_char_key(w, 8);
}

static void pump_xevents(void) {
    XEvent ev;
    if (xdisplay == NULL) return;
    while (XPending(xdisplay) > 0) {
        XNextEvent(xdisplay, &ev);
        switch (ev.type) {
        case Expose: {
            xwin_t *w = find_window(ev.xexpose.window);
            if (w != NULL && ev.xexpose.count == 0) {
                if (w->pixels != NULL)
                    blit_xwin(w, w->pixels, w->pixels_width, w->pixels_height);
                enqueue_event(PAL_EVENT_PAINT, w, 0, 0, 0, 0);
            }
            break;
        }
        case ConfigureNotify: {
            xwin_t *w = find_window(ev.xconfigure.window);
            if (w != NULL) {
                w->width = ev.xconfigure.width;
                w->height = ev.xconfigure.height;
                enqueue_event(PAL_EVENT_RESIZE, w, w->width, w->height, 0, 0);
            }
            break;
        }
        case ClientMessage:
            if (ev.xclient.message_type == g_wm_protocols &&
                    (Atom)ev.xclient.data.l[0] == g_wm_delete)
                enqueue_event(PAL_EVENT_CLOSE, find_window(ev.xclient.window),
                    0, 0, 0, 0);
            break;
        case DestroyNotify: {
            xwin_t *w = find_window(ev.xdestroywindow.window);
            if (w != NULL && !w->destroying) {
                w->window = 0;
                enqueue_event(PAL_EVENT_CLOSE, w, 0, 0, 0, 0);
            }
            break;
        }
        case ButtonPress: {
            xwin_t *w = find_window(ev.xbutton.window);
            int btn = map_button(ev.xbutton.button);
            if (w != NULL && btn != 0) {
                XSetInputFocus(w->display, w->window, RevertToPointerRoot,
                    CurrentTime);
                enqueue_event(PAL_EVENT_MOUSE, w,
                    ev.xbutton.x, ev.xbutton.y, 1, btn);
            }
            break;
        }
        case ButtonRelease: {
            xwin_t *w = find_window(ev.xbutton.window);
            int btn = map_button(ev.xbutton.button);
            if (w != NULL && btn != 0)
                enqueue_event(PAL_EVENT_MOUSE, w,
                    ev.xbutton.x, ev.xbutton.y, 0, btn);
            break;
        }
        case MotionNotify: {
            xwin_t *w = find_window(ev.xmotion.window);
            if (w != NULL && (ev.xmotion.state & Button1Mask))
                enqueue_event(PAL_EVENT_MOUSE, w,
                    ev.xmotion.x, ev.xmotion.y, 1, 1);
            break;
        }
        case KeyPress: {
            xwin_t *w = find_window(ev.xkey.window);
            if (w != NULL) handle_key_press(w, &ev.xkey);
            break;
        }
        default:
            break;
        }
    }
}

static void ensure_font(void) {
    if (g_font_tried || xdisplay == NULL) return;
    g_font_tried = 1;
    g_font = XLoadQueryFont(xdisplay,
        "-misc-fixed-medium-r-normal--16-140-75-75-c-80-iso10646-1");
    if (g_font == NULL) g_font = XLoadQueryFont(xdisplay, "fixed");
    if (g_font == NULL) g_font = XLoadQueryFont(xdisplay, "12x13");
}

int palx_init(void) {
    if (xdisplay == NULL) xdisplay = XOpenDisplay(NULL);
    if (xdisplay != NULL) {
        if (g_wm_protocols == 0)
            g_wm_protocols = XInternAtom(xdisplay, "WM_PROTOCOLS", False);
        if (g_wm_delete == 0)
            g_wm_delete = XInternAtom(xdisplay, "WM_DELETE_WINDOW", False);
    }
    return 0;
}

void *palx_create_window(const void *title_desc, int width, int height, int flags) {
    (void)flags;
    xwin_t *w;
    if (xdisplay == NULL) palx_init();
    w = (xwin_t *)calloc(1, sizeof(xwin_t));
    if (w == NULL) return NULL;
    w->width = width;
    w->height = height;
    w->title = desc_to_c(title_desc);
    w->display = xdisplay;
    if (xdisplay != NULL) {
        int screen = DefaultScreen(xdisplay);
        Window root = RootWindow(xdisplay, screen);
        w->window = XCreateSimpleWindow(xdisplay, root, 10, 10, (unsigned int)width,
            (unsigned int)height, 1, BlackPixel(xdisplay, screen),
            WhitePixel(xdisplay, screen));
        if (w->title != NULL) XStoreName(xdisplay, w->window, w->title);
        if (g_wm_delete != 0)
            XSetWMProtocols(xdisplay, w->window, &g_wm_delete, 1);
        XSelectInput(xdisplay, w->window, ExposureMask | KeyPressMask |
            ButtonPressMask | ButtonReleaseMask | ButtonMotionMask |
            StructureNotifyMask);
        w->next = g_windows;
        g_windows = w;
    }
    return w;
}

void palx_show_window(void *p) {
    xwin_t *w = (xwin_t *)p;
    if (w == NULL || w->display == NULL || w->window == 0) return;
    XMapWindow(w->display, w->window);
    XFlush(w->display);
    enqueue_event(PAL_EVENT_PAINT, w, 0, 0, 0, 0);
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

static void blit_xwin(xwin_t *w, const unsigned char *src, int width, int height) {
    XImage *image;
    char *data;
    int row;
    if (w->display == NULL || w->window == 0 || width <= 0 || height <= 0) return;
    data = (char *)malloc((size_t)width * (size_t)height * 4);
    if (data == NULL) return;
    for (row = 0; row < height; ++row)
        memcpy(data + (size_t)row * width * 4, src + (size_t)row * width * 4,
            (size_t)width * 4);
    image = XCreateImage(w->display, DefaultVisual(w->display, DefaultScreen(w->display)),
        (unsigned int)DefaultDepth(w->display, DefaultScreen(w->display)),
        ZPixmap, 0, data, (unsigned int)width, (unsigned int)height, 32, width * 4);
    if (image == NULL) {
        free(data);
        return;
    }
    XPutImage(w->display, w->window, DefaultGC(w->display, DefaultScreen(w->display)),
        image, 0, 0, 0, 0, (unsigned int)width, (unsigned int)height);
    XDestroyImage(image);
    XFlush(w->display);
}

void palx_present(void *pixels, int width, int height, int stride, void *p) {
    xwin_t *w = (xwin_t *)p;
    int row;
    if (w == NULL || w->display == NULL || w->window == 0 || pixels == NULL ||
            width <= 0 || height <= 0 || stride < width * 4) return;
    if (w->pixels == NULL || w->pixels_width != width || w->pixels_height != height) {
        unsigned char *next = (unsigned char *)realloc(w->pixels,
            (size_t)width * (size_t)height * 4);
        if (next == NULL) return;
        w->pixels = next;
        w->pixels_width = width;
        w->pixels_height = height;
    }
    for (row = 0; row < height; ++row)
        memcpy(w->pixels + (size_t)row * width * 4,
            (const unsigned char *)pixels + (size_t)row * stride,
            (size_t)width * 4);
    blit_xwin(w, w->pixels, width, height);
}

int palx_poll_event(void *event_ptr) {
    if (g_quit && !g_quit_reported) {
        g_quit_reported = 1;
        enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
    if (dequeue_event(event_ptr)) return 1;
    pump_xevents();
    if (g_quit && !g_quit_reported) {
        g_quit_reported = 1;
        enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
    return dequeue_event(event_ptr);
}

int palx_wait_event(void *event_ptr, int timeout) {
    long long deadline;
    if (palx_poll_event(event_ptr)) return 1;
    if (timeout <= 0) return 0;
    deadline = palx_now_ms() + timeout;
    while (!g_quit) {
        long long now = palx_now_ms();
        long long remain = deadline - now;
        struct timeval tv;
        fd_set fds;
        int fd = -1;
        if (remain <= 0) break;
        if (remain > 50) remain = 50;
        tv.tv_sec = (time_t)(remain / 1000);
        tv.tv_usec = (long)((remain % 1000) * 1000);
        FD_ZERO(&fds);
        if (xdisplay != NULL) {
            fd = ConnectionNumber(xdisplay);
            FD_SET(fd, &fds);
        }
        select(fd + 1, &fds, NULL, NULL, &tv);
        if (palx_poll_event(event_ptr)) return 1;
    }
    return palx_poll_event(event_ptr);
}

long long palx_now_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (long long)tv.tv_sec * 1000LL + (long long)tv.tv_usec / 1000LL;
}

void palx_quit(void) {
    g_quit = 1;
}

void palx_destroy_window(void *p) {
    xwin_t *w = (xwin_t *)p;
    xwin_t **link;
    if (w == NULL) return;
    w->destroying = 1;
    purge_events_for_window(w);
    for (link = &g_windows; *link != NULL; link = &(*link)->next) {
        if (*link == w) {
            *link = w->next;
            break;
        }
    }
    if (w->display != NULL && w->window != 0) {
        XDestroyWindow(w->display, w->window);
        XFlush(w->display);
    }
    free(w->pixels);
    free(w->title);
    free(w);
}

void palx_inject_event(int type, void *window, int x, int y, int key, int button) {
    enqueue_event(type, (xwin_t *)window, x, y, key, button);
}

static unsigned int x11_ascii_lower(unsigned int c) {
    return (c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : c;
}

static int x11_is_dark(void) {
    const char *t = getenv("GTK_THEME");
    if (t == NULL) return 0;
    for (const char *p = t; *p != '\0'; ++p) {
        if (strlen(p) >= 4 && x11_ascii_lower((unsigned char)p[0]) == 'd' &&
                x11_ascii_lower((unsigned char)p[1]) == 'a' &&
                x11_ascii_lower((unsigned char)p[2]) == 'r' &&
                x11_ascii_lower((unsigned char)p[3]) == 'k') return 1;
    }
    return 0;
}

static uint32_t x11_mix_rgb(uint32_t fg, uint32_t bg,
        unsigned int num, unsigned int den) {
    unsigned int ar = (fg >> 16) & 0xFFu, ag = (fg >> 8) & 0xFFu, ab = fg & 0xFFu;
    unsigned int br = (bg >> 16) & 0xFFu, bg_g = (bg >> 8) & 0xFFu, bb = bg & 0xFFu;
    unsigned int r = (ar * num + br * (den - num)) / den;
    unsigned int g = (ag * num + bg_g * (den - num)) / den;
    unsigned int b = (ab * num + bb * (den - num)) / den;
    return (r << 16) | (g << 8) | b;
}

int palx_theme_color(int role) {
    int dark = x11_is_dark();
    uint32_t accent, input_bg;
    switch (role) {
        case 0:
            return dark ? (int)(36u * 65536u + 36u * 256u + 36u)
                        : (int)(250u * 65536u + 250u * 256u + 250u);
        case 1:
            return dark ? (int)(54u * 65536u + 54u * 256u + 54u)
                        : (int)(237u * 65536u + 237u * 256u + 237u);
        case 2:
            return dark ? (int)(100u * 65536u + 100u * 256u + 100u)
                        : (int)(180u * 65536u + 180u * 256u + 180u);
        case 3:
            return dark ? (int)(45u * 65536u + 45u * 256u + 45u)
                        : (int)(255u * 65536u + 255u * 256u + 255u);
        case 4:
            return dark ? (int)(238u * 65536u + 238u * 256u + 238u)
                        : (int)(35u * 65536u + 35u * 256u + 35u);
        case 5:
            return (int)(53u * 65536u + 132u * 256u + 228u);
        case 6:
            accent = (uint32_t)palx_theme_color(5);
            input_bg = (uint32_t)palx_theme_color(3);
            return (int)x11_mix_rgb(accent, input_bg, dark ? 2u : 1u, 5u);
        case 7:
            return dark ? (int)(90u * 65536u + 90u * 256u + 90u)
                        : (int)(200u * 65536u + 200u * 256u + 200u);
        case 8:
            return dark ? (int)(170u * 65536u + 170u * 256u + 170u)
                        : (int)(110u * 65536u + 110u * 256u + 110u);
        default:
            return 0;
    }
}

int palx_theme_metric(int metric) {
    switch (metric) {
        case 1:
            return 3; /* GTK/Linux style family */
        case 2:
            return 4; /* corner radius in pixels */
        case 3:
            return x11_is_dark();
        default:
            return 0;
    }
}

/* Runtime-loaded Cairo toy text API for native anti-aliased sans-serif text;
   falls back to the Xlib fixed font when libcairo.so.2 is unavailable. */
typedef struct x11_cairo_text_extents {
    double x_bearing;
    double y_bearing;
    double width;
    double height;
    double x_advance;
    double y_advance;
} x11_cairo_text_extents;

typedef struct x11_cairo_api {
    void *lib;
    void *(*create_for_data)(unsigned char *, int, int, int, int);
    void *(*create)(void *);
    void (*select_font_face)(void *, const char *, int, int);
    void (*set_font_size)(void *, double);
    void (*text_extents)(void *, const char *, x11_cairo_text_extents *);
    void (*set_source_rgba)(void *, double, double, double, double);
    void (*move_to)(void *, double, double);
    void (*show_text)(void *, const char *);
    void (*surface_flush)(void *);
    void (*destroy)(void *);
    void (*surface_destroy)(void *);
} x11_cairo_api;

static x11_cairo_api g_x11_cairo;

static int x11_load_cairo(void) {
#ifdef UT_PAL_NO_DLOPEN
    return 0;
#else
    static int state = 0; /* 0 unknown, 1 loaded, -1 unavailable */
    void *sym;
    if (state != 0) return state == 1;
    state = -1;
    g_x11_cairo.lib = dlopen("libcairo.so.2", RTLD_NOW | RTLD_LOCAL);
    if (g_x11_cairo.lib == NULL) return 0;
#define X11_CAIRO_LOAD(member, name) do { \
        sym = dlsym(g_x11_cairo.lib, name); \
        if (sym == NULL) goto fail; \
        _Static_assert(sizeof(g_x11_cairo.member) == sizeof(sym), \
            "function pointer size matches void*"); \
        memcpy(&g_x11_cairo.member, &sym, sizeof(sym)); \
    } while (0)
    X11_CAIRO_LOAD(create_for_data, "cairo_image_surface_create_for_data");
    X11_CAIRO_LOAD(create, "cairo_create");
    X11_CAIRO_LOAD(select_font_face, "cairo_select_font_face");
    X11_CAIRO_LOAD(set_font_size, "cairo_set_font_size");
    X11_CAIRO_LOAD(text_extents, "cairo_text_extents");
    X11_CAIRO_LOAD(set_source_rgba, "cairo_set_source_rgba");
    X11_CAIRO_LOAD(move_to, "cairo_move_to");
    X11_CAIRO_LOAD(show_text, "cairo_show_text");
    X11_CAIRO_LOAD(surface_flush, "cairo_surface_flush");
    X11_CAIRO_LOAD(destroy, "cairo_destroy");
    X11_CAIRO_LOAD(surface_destroy, "cairo_surface_destroy");
#undef X11_CAIRO_LOAD
    state = 1;
    return 1;
fail:
    dlclose(g_x11_cairo.lib);
    g_x11_cairo.lib = NULL;
    return 0;
#endif
}

static void x11_cairo_draw_text(void *pixels, int width, int height,
        int stride, const char *text, int x, int y) {
    uint32_t tc;
    void *surface, *cr;
    for (int row = 0; row < height; ++row) {
        uint32_t *px = (uint32_t *)((unsigned char *)pixels +
            (size_t)row * (size_t)stride);
        for (int col = 0; col < width; ++col) px[col] |= 0xff000000u;
    }
    surface = g_x11_cairo.create_for_data((unsigned char *)pixels, 0,
        width, height, stride); /* CAIRO_FORMAT_ARGB32 = 0 */
    if (surface == NULL) goto restore_alpha;
    cr = g_x11_cairo.create(surface);
    if (cr == NULL) {
        g_x11_cairo.surface_destroy(surface);
        goto restore_alpha;
    }
    g_x11_cairo.select_font_face(cr, "sans-serif", 0, 0);
    g_x11_cairo.set_font_size(cr, 16.0);
    tc = (uint32_t)palx_theme_color(4);
    g_x11_cairo.set_source_rgba(cr,
        (double)((tc >> 16) & 0xFFu) / 255.0,
        (double)((tc >> 8) & 0xFFu) / 255.0,
        (double)(tc & 0xFFu) / 255.0, 1.0);
    g_x11_cairo.move_to(cr, (double)x, (double)(y + 13));
    g_x11_cairo.show_text(cr, text);
    g_x11_cairo.surface_flush(surface);
    g_x11_cairo.destroy(cr);
    g_x11_cairo.surface_destroy(surface);
restore_alpha:
    for (int row = 0; row < height; ++row) {
        uint32_t *px = (uint32_t *)((unsigned char *)pixels +
            (size_t)row * (size_t)stride);
        for (int col = 0; col < width; ++col) px[col] &= 0x00ffffffu;
    }
}

int palx_text_measure(const void *text_desc, int size) {
    char *text = desc_to_c(text_desc);
    int result = 0;
    int len = desc_len(text_desc);
    if (size <= 0) size = 16;
    if (text != NULL && x11_load_cairo()) {
        void *cr = g_x11_cairo.create(NULL);
        if (cr != NULL) {
            x11_cairo_text_extents ext;
            memset(&ext, 0, sizeof(ext));
            g_x11_cairo.select_font_face(cr, "sans-serif", 0, 0);
            g_x11_cairo.set_font_size(cr, (double)size);
            g_x11_cairo.text_extents(cr, text, &ext);
            g_x11_cairo.destroy(cr);
            result = (int)(ext.x_advance + 0.5);
            free(text);
            return result > 0 ? result : len * (size > 8 ? size / 2 : 8);
        }
    }
    ensure_font();
    if (text != NULL && g_font != NULL && xdisplay != NULL) {
        result = XTextWidth(g_font, text, len);
        if (size != 16) result = (result * size + 8) / 16;
    }
    free(text);
    return result > 0 ? result : len * (size > 8 ? size / 2 : 8);
}

static unsigned long mask_shift(unsigned long mask) {
    unsigned long shift = 0;
    while (mask != 0 && (mask & 1UL) == 0) {
        mask >>= 1;
        ++shift;
    }
    return shift;
}

static unsigned int channel_8bit(unsigned long pixel, unsigned long mask) {
    unsigned long shift = mask_shift(mask);
    unsigned long m = mask >> shift;
    unsigned long v = (pixel & mask) >> shift;
    if (m == 0) return 0;
    return (unsigned int)((v * 255UL) / m);
}

void palx_text_draw(void *pixels, int width, int height, int stride,
        const void *text_desc, int x, int y) {
    char *text;
    int len = desc_len(text_desc);
    Pixmap pm;
    GC gc;
    XImage *src_img;
    XImage *back;
    char *data;
    int screen;
    int row, col;
    int ascent = 13;
    unsigned int fg;

    if (pixels == NULL || width <= 0 || height <= 0 || stride < width * 4 ||
            text_desc == NULL || len <= 0) return;
    if (x11_load_cairo()) {
        text = desc_to_c(text_desc);
        if (text == NULL) return;
        x11_cairo_draw_text(pixels, width, height, stride, text, x, y);
        free(text);
        return;
    }
    if (xdisplay == NULL) return;
    text = desc_to_c(text_desc);
    if (text == NULL) return;
    screen = DefaultScreen(xdisplay);
    ensure_font();
    if (g_font != NULL) ascent = g_font->ascent;

    pm = XCreatePixmap(xdisplay, RootWindow(xdisplay, screen),
        (unsigned int)width, (unsigned int)height,
        (unsigned int)DefaultDepth(xdisplay, screen));
    gc = XCreateGC(xdisplay, pm, 0, NULL);

    data = (char *)malloc((size_t)width * (size_t)height * 4);
    if (data != NULL) {
        for (row = 0; row < height; ++row)
            memcpy(data + (size_t)row * width * 4,
                (const unsigned char *)pixels + (size_t)row * stride,
                (size_t)width * 4);
        src_img = XCreateImage(xdisplay,
            DefaultVisual(xdisplay, screen),
            (unsigned int)DefaultDepth(xdisplay, screen),
            ZPixmap, 0, data, (unsigned int)width, (unsigned int)height, 32,
            width * 4);
        if (src_img != NULL) {
            XPutImage(xdisplay, pm, gc, src_img, 0, 0, 0, 0,
                (unsigned int)width, (unsigned int)height);
            XDestroyImage(src_img);
        } else {
            free(data);
        }
    }

    fg = (unsigned int)palx_theme_color(4) & 0xffffffu;
    XSetForeground(xdisplay, gc, (unsigned long)fg);
    if (g_font != NULL) XSetFont(xdisplay, gc, g_font->fid);
    XDrawString(xdisplay, pm, gc, x, y + ascent, text, len);

    back = XGetImage(xdisplay, pm, 0, 0, (unsigned int)width,
        (unsigned int)height, AllPlanes, ZPixmap);
    if (back != NULL) {
        for (row = 0; row < height; ++row) {
            unsigned int *dst = (unsigned int *)((unsigned char *)pixels +
                (size_t)row * stride);
            for (col = 0; col < width; ++col) {
                unsigned long px = XGetPixel(back, col, row);
                dst[col] = (channel_8bit(px, back->red_mask) << 16) |
                    (channel_8bit(px, back->green_mask) << 8) |
                    channel_8bit(px, back->blue_mask);
            }
        }
        XDestroyImage(back);
    }

    XFreeGC(xdisplay, gc);
    XFreePixmap(xdisplay, pm);
    free(text);
}
