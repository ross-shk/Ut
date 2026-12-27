/* platform/wayland/pal_wayland_shim.c — Wayland backend PAL shim (v2).
   Spec: specs/pal.json. Owner: platform. Poll-based: owns Wayland listeners
   and queues PalEvent records; never calls PL/I. */
#define _GNU_SOURCE
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <poll.h>
#include <sys/time.h>
#include <time.h>
#include <fcntl.h>
#include <dlfcn.h>
#include <sys/mman.h>

#include <wayland-client.h>
#include "xdg-shell-client-protocol.h"

#define PAL_EVENT_PAINT 1
#define PAL_EVENT_QUIT 2
#define PAL_EVENT_RESIZE 3
#define PAL_EVENT_KEY 4
#define PAL_EVENT_MOUSE 5
#define PAL_EVENT_CLOSE 7

#define WL_BTN_LEFT 272u
#define WL_BTN_RIGHT 273u
#define WL_BTN_MIDDLE 274u

typedef struct palwl_window {
    struct wl_surface *surface;
    struct xdg_surface *xdg_surface;
    struct xdg_toplevel *xdg_toplevel;
    int width;
    int height;
    int mapped;
    int destroying;
    int closing;
    char *title;
    /* presentation state */
    void *pixels;
    int pixel_width;
    int pixel_height;
    int pixel_stride;
    struct wl_buffer *buffer;
    struct wl_shm_pool *pool;
    void *shm_data;
    size_t shm_size;
    struct palwl_window *next_win;
} palwl_window;

typedef struct palwl_event {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
    struct palwl_event *next;
} palwl_event;

typedef struct {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
} palwl_event_output;

static struct wl_display *g_display = NULL;
static struct wl_registry *g_registry = NULL;
static struct wl_compositor *g_compositor = NULL;
static struct xdg_wm_base *g_wm_base = NULL;
static struct wl_shm *g_shm = NULL;
static struct wl_seat *g_seat = NULL;
static struct wl_pointer *g_pointer = NULL;
static struct wl_keyboard *g_keyboard = NULL;

static palwl_window *g_windows = NULL;
static palwl_window *g_pointer_win = NULL;
static palwl_window *g_kb_win = NULL;
static int g_ptr_x = 0;
static int g_ptr_y = 0;
static int g_left_down = 0;
static int g_shift = 0;

static palwl_event *g_event_head = NULL;
static palwl_event *g_event_tail = NULL;
static volatile int g_quit = 0;
static int g_quit_reported = 0;

/* self-pipe for quit wakeup */
static int g_wake_r = -1;
static int g_wake_w = -1;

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
    char *copy;
    if (len < 0) return NULL;
    copy = (char *)malloc((size_t)len + 1);
    if (copy == NULL) return NULL;
    memcpy(copy, desc_data(desc), (size_t)len);
    copy[len] = '\0';
    return copy;
}

static void enqueue_event(int type, palwl_window *window,
    int x, int y, int key, int button) {
    palwl_event *event;
    if (window != NULL && window->destroying) return;
    event = (palwl_event *)calloc(1, sizeof(palwl_event));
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
    palwl_event *event;
    palwl_event_output *output;
    if (event_ptr == NULL || g_event_head == NULL) return 0;
    event = g_event_head;
    g_event_head = event->next;
    if (g_event_head == NULL) g_event_tail = NULL;
    output = (palwl_event_output *)event_ptr;
    memset(output, 0, sizeof(*output));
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

static void purge_events_for_window(palwl_window *window) {
    palwl_event *event = g_event_head;
    palwl_event *previous = NULL;
    while (event != NULL) {
        palwl_event *next = event->next;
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

static palwl_window *find_window_by_surface(struct wl_surface *surface) {
    palwl_window *w;
    if (surface == NULL) return NULL;
    for (w = g_windows; w != NULL; w = w->next_win) {
        if (w->surface == surface && !w->destroying) return w;
    }
    return NULL;
}

/* --- Wayland listeners --- */

static void seat_handle_capabilities(void *data, struct wl_seat *seat,
    uint32_t caps);

static void pointer_handle_enter(void *data, struct wl_pointer *pointer,
    uint32_t serial, struct wl_surface *surface,
    wl_fixed_t surface_x, wl_fixed_t surface_y) {
    (void)data; (void)pointer; (void)serial;
    g_pointer_win = find_window_by_surface(surface);
    g_ptr_x = wl_fixed_to_int(surface_x);
    g_ptr_y = wl_fixed_to_int(surface_y);
}

static void pointer_handle_leave(void *data, struct wl_pointer *pointer,
    uint32_t serial, struct wl_surface *surface) {
    (void)data; (void)pointer; (void)serial;
    if (find_window_by_surface(surface) == g_pointer_win) g_pointer_win = NULL;
}

static void pointer_handle_motion(void *data, struct wl_pointer *pointer,
    uint32_t time, wl_fixed_t surface_x, wl_fixed_t surface_y) {
    (void)data; (void)pointer; (void)time;
    g_ptr_x = wl_fixed_to_int(surface_x);
    g_ptr_y = wl_fixed_to_int(surface_y);
    if (g_left_down && g_pointer_win != NULL)
        enqueue_event(PAL_EVENT_MOUSE, g_pointer_win, g_ptr_x, g_ptr_y, 1, 1);
}

static void pointer_handle_button(void *data, struct wl_pointer *pointer,
    uint32_t serial, uint32_t time, uint32_t button, uint32_t state) {
    int btn = 0;
    int pressed = (state == WL_POINTER_BUTTON_STATE_PRESSED);
    (void)data; (void)pointer; (void)serial; (void)time;
    if (button == WL_BTN_LEFT) {
        g_left_down = pressed;
        btn = 1;
    } else if (button == WL_BTN_RIGHT) {
        btn = 2;
    } else if (button == WL_BTN_MIDDLE) {
        btn = 3;
    }
    if (btn != 0 && g_pointer_win != NULL)
        enqueue_event(PAL_EVENT_MOUSE, g_pointer_win,
            g_ptr_x, g_ptr_y, pressed, btn);
}

static void pointer_handle_axis(void *data, struct wl_pointer *pointer,
    uint32_t time, uint32_t axis, wl_fixed_t value) {
    (void)data; (void)pointer; (void)time; (void)axis; (void)value;
}

static void pointer_handle_frame(void *data, struct wl_pointer *pointer) {
    (void)data; (void)pointer;
}

static void pointer_handle_axis_source(void *data, struct wl_pointer *pointer,
    uint32_t axis_source) {
    (void)data; (void)pointer; (void)axis_source;
}

static void pointer_handle_axis_stop(void *data, struct wl_pointer *pointer,
    uint32_t time, uint32_t axis) {
    (void)data; (void)pointer; (void)time; (void)axis;
}

static void pointer_handle_axis_discrete(void *data, struct wl_pointer *pointer,
    uint32_t axis, int32_t discrete) {
    (void)data; (void)pointer; (void)axis; (void)discrete;
}

static const struct wl_pointer_listener g_pointer_listener = {
    .enter = pointer_handle_enter,
    .leave = pointer_handle_leave,
    .motion = pointer_handle_motion,
    .button = pointer_handle_button,
    .axis = pointer_handle_axis,
    .frame = pointer_handle_frame,
    .axis_source = pointer_handle_axis_source,
    .axis_stop = pointer_handle_axis_stop,
    .axis_discrete = pointer_handle_axis_discrete,
};

/* US-layout evdev (Wayland key - 8) to ASCII translation for software controls. */
static int evdev_to_ascii(int code, int shift) {
    if (code == 1) return 27;
    if (code == 14) return 8;
    if (code == 28 || code == 96) return 13;
    if (code == 57) return ' ';
    if (code >= 2 && code <= 11) {
        static const char unshifted[10] = "1234567890";
        static const char shifted[10] = "!@#$%^&*()";
        return shift ? shifted[code - 2] : unshifted[code - 2];
    }
    if (code >= 16 && code <= 25) {
        static const char letters[10] = "qwertyuiop";
        char c = letters[code - 16];
        return shift ? (c - 'a' + 'A') : c;
    }
    if (code >= 30 && code <= 38) {
        static const char letters[9] = "asdfghjkl";
        char c = letters[code - 30];
        return shift ? (c - 'a' + 'A') : c;
    }
    if (code >= 44 && code <= 50) {
        static const char letters[7] = "zxcvbnm";
        char c = letters[code - 44];
        return shift ? (c - 'a' + 'A') : c;
    }
    switch (code) {
    case 12: return shift ? '_' : '-';
    case 13: return shift ? '+' : '=';
    case 26: return shift ? '{' : '[';
    case 27: return shift ? '}' : ']';
    case 39: return shift ? ':' : ';';
    case 40: return shift ? '"' : '\'';
    case 41: return shift ? '~' : '`';
    case 43: return shift ? '|' : '\\';
    case 51: return shift ? '<' : ',';
    case 52: return shift ? '>' : '.';
    case 53: return shift ? '?' : '/';
    default: return 0;
    }
}

static void keyboard_handle_keymap(void *data, struct wl_keyboard *keyboard,
    uint32_t format, int32_t fd, uint32_t size) {
    (void)data; (void)keyboard; (void)format; (void)size;
    if (fd >= 0) close(fd);
}

static void keyboard_handle_enter(void *data, struct wl_keyboard *keyboard,
    uint32_t serial, struct wl_surface *surface, struct wl_array *keys) {
    (void)data; (void)keyboard; (void)serial; (void)keys;
    g_kb_win = find_window_by_surface(surface);
}

static void keyboard_handle_leave(void *data, struct wl_keyboard *keyboard,
    uint32_t serial, struct wl_surface *surface) {
    (void)data; (void)keyboard; (void)serial;
    if (find_window_by_surface(surface) == g_kb_win) {
        g_kb_win = NULL;
        g_shift = 0;
    }
}

static void keyboard_handle_key(void *data, struct wl_keyboard *keyboard,
    uint32_t serial, uint32_t time, uint32_t key, uint32_t state) {
    int code = (int)key - 8;
    int pressed = (state == WL_KEYBOARD_KEY_STATE_PRESSED);
    (void)data; (void)keyboard; (void)serial; (void)time;
    if (code == 42 || code == 54) {
        g_shift = pressed;
        return;
    }
    if (pressed && g_kb_win != NULL) {
        int ascii = evdev_to_ascii(code, g_shift);
        if (ascii != 0)
            enqueue_event(PAL_EVENT_KEY, g_kb_win, 2, 0, ascii, 0);
    }
}

static void keyboard_handle_modifiers(void *data, struct wl_keyboard *keyboard,
    uint32_t serial, uint32_t mods_depressed, uint32_t mods_latched,
    uint32_t mods_locked, uint32_t group) {
    (void)data; (void)keyboard; (void)serial;
    (void)mods_depressed; (void)mods_latched; (void)mods_locked; (void)group;
}

static void keyboard_handle_repeat_info(void *data, struct wl_keyboard *keyboard,
    int32_t rate, int32_t delay) {
    (void)data; (void)keyboard; (void)rate; (void)delay;
}

static const struct wl_keyboard_listener g_keyboard_listener = {
    .keymap = keyboard_handle_keymap,
    .enter = keyboard_handle_enter,
    .leave = keyboard_handle_leave,
    .key = keyboard_handle_key,
    .modifiers = keyboard_handle_modifiers,
    .repeat_info = keyboard_handle_repeat_info,
};

static void seat_handle_capabilities(void *data, struct wl_seat *seat,
    uint32_t caps) {
    (void)data;
    if (caps & WL_SEAT_CAPABILITY_POINTER) {
        if (g_pointer == NULL) {
            g_pointer = wl_seat_get_pointer(seat);
            if (g_pointer != NULL)
                wl_pointer_add_listener(g_pointer, &g_pointer_listener, NULL);
        }
    } else if (g_pointer != NULL) {
        wl_pointer_destroy(g_pointer);
        g_pointer = NULL;
        g_pointer_win = NULL;
        g_left_down = 0;
    }
    if (caps & WL_SEAT_CAPABILITY_KEYBOARD) {
        if (g_keyboard == NULL) {
            g_keyboard = wl_seat_get_keyboard(seat);
            if (g_keyboard != NULL)
                wl_keyboard_add_listener(g_keyboard, &g_keyboard_listener, NULL);
        }
    } else if (g_keyboard != NULL) {
        wl_keyboard_destroy(g_keyboard);
        g_keyboard = NULL;
        g_kb_win = NULL;
        g_shift = 0;
    }
}

static void seat_handle_name(void *data, struct wl_seat *seat, const char *name) {
    (void)data; (void)seat; (void)name;
}

static const struct wl_seat_listener g_seat_listener = {
    .capabilities = seat_handle_capabilities,
    .name = seat_handle_name,
};

static void registry_handle_global(void *data, struct wl_registry *registry,
    uint32_t name, const char *interface, uint32_t version) {
    (void)data;
    if (strcmp(interface, wl_compositor_interface.name) == 0) {
        g_compositor = (struct wl_compositor *)wl_registry_bind(
            registry, name, &wl_compositor_interface, version < 4 ? version : 4);
    } else if (strcmp(interface, xdg_wm_base_interface.name) == 0) {
        g_wm_base = (struct xdg_wm_base *)wl_registry_bind(
            registry, name, &xdg_wm_base_interface, 1);
    } else if (strcmp(interface, wl_shm_interface.name) == 0) {
        g_shm = (struct wl_shm *)wl_registry_bind(
            registry, name, &wl_shm_interface, 1);
    } else if (strcmp(interface, wl_seat_interface.name) == 0) {
        if (g_seat == NULL) {
            g_seat = (struct wl_seat *)wl_registry_bind(
                registry, name, &wl_seat_interface,
                version < 4 ? version : 4);
            if (g_seat != NULL)
                wl_seat_add_listener(g_seat, &g_seat_listener, NULL);
        }
    }
}

static void registry_handle_global_remove(void *data, struct wl_registry *registry,
    uint32_t name) {
    (void)data; (void)registry; (void)name;
}

static const struct wl_registry_listener g_registry_listener = {
    .global = registry_handle_global,
    .global_remove = registry_handle_global_remove,
};

static void wm_base_ping(void *data, struct xdg_wm_base *wm_base, uint32_t serial) {
    (void)data;
    xdg_wm_base_pong(wm_base, serial);
}

static const struct xdg_wm_base_listener g_wm_base_listener = {
    .ping = wm_base_ping,
};

static void xdg_surface_configure(void *data, struct xdg_surface *surface,
    uint32_t serial) {
    palwl_window *w = (palwl_window *)data;
    xdg_surface_ack_configure(surface, serial);
    if (w != NULL && !w->mapped) {
        w->mapped = 1;
        wl_surface_commit(w->surface);
    }
    if (w != NULL) {
        enqueue_event(PAL_EVENT_PAINT, w, 0, 0, 0, 0);
    }
}

static const struct xdg_surface_listener g_xdg_surface_listener = {
    .configure = xdg_surface_configure,
};

static void toplevel_configure(void *data, struct xdg_toplevel *toplevel,
    int32_t width, int32_t height, struct wl_array *states) {
    (void)toplevel; (void)states;
    palwl_window *w = (palwl_window *)data;
    if (w == NULL) return;
    if (width > 0) w->width = width;
    if (height > 0) w->height = height;
    enqueue_event(PAL_EVENT_RESIZE, w, w->width, w->height, 0, 0);
}

static void toplevel_close(void *data, struct xdg_toplevel *toplevel) {
    (void)toplevel;
    palwl_window *w = (palwl_window *)data;
    if (w == NULL) return;
    w->closing = 1;
    enqueue_event(PAL_EVENT_CLOSE, w, 0, 0, 0, 0);
}

static const struct xdg_toplevel_listener g_toplevel_listener = {
    .configure = toplevel_configure,
    .close = toplevel_close,
};

static void buffer_release(void *data, struct wl_buffer *buffer) {
    (void)data;
    /* pool/buffer freed in present path; nothing extra needed here */
    (void)buffer;
}

static const struct wl_buffer_listener g_buffer_listener = {
    .release = buffer_release,
};

/* --- self-pipe --- */

static void wake_pipe_init(void) {
    int fds[2];
    if (pipe(fds) == 0) {
        g_wake_r = fds[0];
        g_wake_w = fds[1];
        fcntl(g_wake_r, F_SETFL, O_NONBLOCK);
        fcntl(g_wake_w, F_SETFL, O_NONBLOCK);
    }
}

static void wake_pipe_signal(void) {
    char c = 1;
    if (g_wake_w >= 0) {
        (void)write(g_wake_w, &c, 1);
    }
}

static void wake_pipe_drain(void) {
    char buf[64];
    if (g_wake_r >= 0) {
        while (read(g_wake_r, buf, sizeof(buf)) > 0) { }
    }
}

/* --- public API --- */

int palwl_init(void) {
    if (g_display == NULL) {
        g_display = wl_display_connect(NULL);
    }
    if (g_display != NULL && g_registry == NULL) {
        g_registry = wl_display_get_registry(g_display);
        wl_registry_add_listener(g_registry, &g_registry_listener, NULL);
        wl_display_roundtrip(g_display);
        if (g_wm_base != NULL) {
            xdg_wm_base_add_listener(g_wm_base, &g_wm_base_listener, NULL);
        }
        /* Ensure seat capabilities create pointer/keyboard proxies. */
        wl_display_roundtrip(g_display);
    }
    if (g_wake_r < 0) wake_pipe_init();
    return 0;
}

void *palwl_create_window(const void *title_desc, int width, int height, int flags) {
    palwl_window *w;
    (void)flags;
    if (width <= 0) width = 640;
    if (height <= 0) height = 480;
    w = (palwl_window *)calloc(1, sizeof(palwl_window));
    if (w == NULL) return NULL;
    w->width = width;
    w->height = height;
    w->title = desc_to_c(title_desc);
    w->next_win = g_windows;
    g_windows = w;
    if (g_display == NULL) {
        /* no compositor: keep handle but surface-less (NULL-safe) */
        return w;
    }
    if (g_compositor == NULL || g_wm_base == NULL) {
        /* roundtrip again in case globals arrived late */
        if (g_registry == NULL) {
            g_registry = wl_display_get_registry(g_display);
            wl_registry_add_listener(g_registry, &g_registry_listener, NULL);
        }
        wl_display_roundtrip(g_display);
    }
    if (g_compositor != NULL) {
        w->surface = wl_compositor_create_surface(g_compositor);
    }
    if (w->surface != NULL && g_wm_base != NULL) {
        w->xdg_surface = xdg_wm_base_get_xdg_surface(g_wm_base, w->surface);
        if (w->xdg_surface != NULL) {
            xdg_surface_add_listener(w->xdg_surface, &g_xdg_surface_listener, w);
            w->xdg_toplevel = xdg_surface_get_toplevel(w->xdg_surface);
            if (w->xdg_toplevel != NULL) {
                xdg_toplevel_add_listener(w->xdg_toplevel, &g_toplevel_listener, w);
                if (w->title != NULL) xdg_toplevel_set_title(w->xdg_toplevel, w->title);
            }
        }
    }
    return w;
}

void palwl_show_window(void *p) {
    palwl_window *w = (palwl_window *)p;
    if (w == NULL) return;
    if (w->surface != NULL) {
        wl_surface_commit(w->surface);
        if (g_display != NULL) wl_display_flush(g_display);
    }
    /* PAINT is delivered asynchronously via the compositor's configure event;
       do not enqueue synchronously, so contract tests see an empty queue here. */
}

void palwl_hide_window(void *p) {
    palwl_window *w = (palwl_window *)p;
    if (w == NULL) return;
    if (w->surface != NULL) {
        wl_surface_attach(w->surface, NULL, 0, 0);
        wl_surface_commit(w->surface);
    }
}

void palwl_set_title(void *p, const void *title_desc) {
    palwl_window *w = (palwl_window *)p;
    if (w == NULL) return;
    free(w->title);
    w->title = desc_to_c(title_desc);
    if (w->xdg_toplevel != NULL && w->title != NULL) {
        xdg_toplevel_set_title(w->xdg_toplevel, w->title);
    }
}

void palwl_present(void *pixels, int width, int height, int stride, void *p) {
    palwl_window *w = (palwl_window *)p;
    int fd;
    size_t size;
    struct wl_shm_pool *pool;
    struct wl_buffer *buffer;
    char *data;
    int src_bytes;
    int y;
    /* PL/I stride is bytes per source row. */
    if (w == NULL || pixels == NULL || width <= 0 || height <= 0 ||
        stride < width * 4) return;
    if (g_display == NULL || g_shm == NULL || w->surface == NULL) return;
    src_bytes = stride;
    size = (size_t)width * 4u * (size_t)height;
    fd = memfd_create("palwl-shm", MFD_CLOEXEC);
    if (fd < 0) return;
    if (ftruncate(fd, (off_t)size) != 0) { close(fd); return; }
    data = (char *)mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) { close(fd); return; }
    for (y = 0; y < height; y++) {
        memcpy(data + (size_t)y * (size_t)width * 4u,
               (const char *)pixels + (size_t)y * (size_t)src_bytes,
               (size_t)width * 4u);
    }
    pool = wl_shm_create_pool(g_shm, fd, (int32_t)size);
    if (pool == NULL) {
        munmap(data, size);
        close(fd);
        return;
    }
    buffer = wl_shm_pool_create_buffer(pool, 0, width, height, width * 4,
        WL_SHM_FORMAT_XRGB8888);
    if (buffer == NULL) {
        wl_shm_pool_destroy(pool);
        munmap(data, size);
        close(fd);
        return;
    }
    wl_buffer_add_listener(buffer, &g_buffer_listener, NULL);
    wl_surface_attach(w->surface, buffer, 0, 0);
    wl_surface_damage(w->surface, 0, 0, width, height);
    wl_surface_commit(w->surface);
    wl_display_flush(g_display);
    close(fd);
    if (w->buffer != NULL) wl_buffer_destroy(w->buffer);
    if (w->pool != NULL) wl_shm_pool_destroy(w->pool);
    if (w->shm_data != NULL) munmap(w->shm_data, w->shm_size);
    w->buffer = buffer;
    w->pool = pool;
    w->pixels = pixels;
    w->pixel_width = width;
    w->pixel_height = height;
    w->pixel_stride = stride;
    w->shm_data = data;
    w->shm_size = size;
}

int palwl_poll_event(void *event_ptr) {
    if (g_display != NULL) {
        wl_display_flush(g_display);
        wl_display_dispatch_pending(g_display);
    }
    wake_pipe_drain();
    if (g_quit && !g_quit_reported) {
        g_quit_reported = 1;
        enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
    return dequeue_event(event_ptr);
}

int palwl_wait_event(void *event_ptr, int timeout) {
    int rc;
    rc = palwl_poll_event(event_ptr);
    if (rc == 1) return 1;
    if (g_quit) return 0;
    if (timeout < 0) timeout = 0;
    if (g_display != NULL) {
        struct pollfd fds[2];
        int nfds = 0;
        int wl_index = nfds;
        int wl_fd = wl_display_get_fd(g_display);
        if (wl_display_prepare_read(g_display) != 0) {
            if (timeout > 0)
                usleep((useconds_t)(timeout < 5 ? timeout : 5) * 1000u);
            return palwl_poll_event(event_ptr);
        }
        fds[nfds].fd = wl_fd; fds[nfds].events = POLLIN; nfds++;
        if (g_wake_r >= 0) {
            fds[nfds].fd = g_wake_r; fds[nfds].events = POLLIN; nfds++;
        }
        wl_display_flush(g_display);
        rc = poll(fds, (nfds_t)nfds, timeout);
        if (rc > 0 && (fds[wl_index].revents & (POLLIN | POLLERR | POLLHUP))) {
            wl_display_read_events(g_display);
            wl_display_dispatch_pending(g_display);
        } else {
            wl_display_cancel_read(g_display);
        }
        wake_pipe_drain();
        if (g_quit && !g_quit_reported) {
            g_quit_reported = 1;
            enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
        }
    } else if (timeout > 0) {
        struct timespec ts;
        ts.tv_sec = timeout / 1000;
        ts.tv_nsec = (long)(timeout % 1000) * 1000000L;
        nanosleep(&ts, NULL);
    }
    return dequeue_event(event_ptr);
}

long long palwl_now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000LL + (long long)ts.tv_nsec / 1000000LL;
}

void palwl_quit(void) {
    g_quit = 1;
    wake_pipe_signal();
}

void palwl_destroy_window(void *p) {
    palwl_window *w = (palwl_window *)p;
    palwl_window **link;
    if (w == NULL) return;
    w->destroying = 1;
    purge_events_for_window(w);
    if (g_pointer_win == w) {
        g_pointer_win = NULL;
        g_left_down = 0;
    }
    if (g_kb_win == w) g_kb_win = NULL;
    for (link = &g_windows; *link != NULL; link = &(*link)->next_win) {
        if (*link == w) {
            *link = w->next_win;
            break;
        }
    }
    if (w->xdg_toplevel != NULL) xdg_toplevel_destroy(w->xdg_toplevel);
    if (w->xdg_surface != NULL) xdg_surface_destroy(w->xdg_surface);
    if (w->surface != NULL) wl_surface_destroy(w->surface);
    if (w->buffer != NULL) wl_buffer_destroy(w->buffer);
    if (w->pool != NULL) wl_shm_pool_destroy(w->pool);
    if (w->shm_data != NULL) munmap(w->shm_data, w->shm_size);
    if (g_display != NULL) wl_display_flush(g_display);
    free(w->title);
    free(w);
}

void palwl_inject_event(int type, void *window, int x, int y, int key, int button) {
    enqueue_event(type, (palwl_window *)window, x, y, key, button);
}

static unsigned int wl_ascii_lower(unsigned int c) {
    return (c >= 'A' && c <= 'Z') ? c + ('a' - 'A') : c;
}

static int wl_is_dark(void) {
    const char *t = getenv("GTK_THEME");
    if (t == NULL) return 0;
    for (const char *p = t; *p != '\0'; ++p) {
        if (strlen(p) >= 4 && wl_ascii_lower((unsigned char)p[0]) == 'd' &&
                wl_ascii_lower((unsigned char)p[1]) == 'a' &&
                wl_ascii_lower((unsigned char)p[2]) == 'r' &&
                wl_ascii_lower((unsigned char)p[3]) == 'k') return 1;
    }
    return 0;
}

static uint32_t wl_mix_rgb(uint32_t fg, uint32_t bg,
        unsigned int num, unsigned int den) {
    unsigned int ar = (fg >> 16) & 0xFFu, ag = (fg >> 8) & 0xFFu, ab = fg & 0xFFu;
    unsigned int br = (bg >> 16) & 0xFFu, bg_g = (bg >> 8) & 0xFFu, bb = bg & 0xFFu;
    unsigned int r = (ar * num + br * (den - num)) / den;
    unsigned int g = (ag * num + bg_g * (den - num)) / den;
    unsigned int b = (ab * num + bb * (den - num)) / den;
    return (r << 16) | (g << 8) | b;
}

int palwl_theme_color(int role) {
    int dark = wl_is_dark();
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
            accent = (uint32_t)palwl_theme_color(5);
            input_bg = (uint32_t)palwl_theme_color(3);
            return (int)wl_mix_rgb(accent, input_bg, dark ? 2u : 1u, 5u);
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

int palwl_theme_metric(int metric) {
    switch (metric) {
        case 1:
            return 3; /* GTK/Linux style family */
        case 2:
            return 4; /* corner radius in pixels */
        case 3:
            return wl_is_dark();
        default:
            return 0;
    }
}

/* Runtime-loaded Cairo toy text API so Wayland renders native sans-serif
   glyphs without linking fontconfig/pango or requiring Cairo at link time. */
typedef struct wl_cairo_text_extents {
    double x_bearing;
    double y_bearing;
    double width;
    double height;
    double x_advance;
    double y_advance;
} wl_cairo_text_extents;

typedef struct wl_cairo_api {
    void *lib;
    void *(*create_for_data)(unsigned char *, int, int, int, int);
    void *(*create)(void *);
    void (*select_font_face)(void *, const char *, int, int);
    void (*set_font_size)(void *, double);
    void (*text_extents)(void *, const char *, wl_cairo_text_extents *);
    void (*set_source_rgba)(void *, double, double, double, double);
    void (*move_to)(void *, double, double);
    void (*show_text)(void *, const char *);
    void (*surface_flush)(void *);
    void (*destroy)(void *);
    void (*surface_destroy)(void *);
} wl_cairo_api;

static wl_cairo_api g_cairo;

static int wl_load_cairo(void) {
    static int state = 0; /* 0 unknown, 1 loaded, -1 unavailable */
    void *sym;
    if (state != 0) return state == 1;
    state = -1;
    g_cairo.lib = dlopen("libcairo.so.2", RTLD_NOW | RTLD_LOCAL);
    if (g_cairo.lib == NULL) return 0;
#define WL_CAIRO_LOAD(member, name) do { \
        sym = dlsym(g_cairo.lib, name); \
        if (sym == NULL) goto fail; \
        _Static_assert(sizeof(g_cairo.member) == sizeof(sym), \
            "function pointer size matches void*"); \
        memcpy(&g_cairo.member, &sym, sizeof(sym)); \
    } while (0)
    WL_CAIRO_LOAD(create_for_data, "cairo_image_surface_create_for_data");
    WL_CAIRO_LOAD(create, "cairo_create");
    WL_CAIRO_LOAD(select_font_face, "cairo_select_font_face");
    WL_CAIRO_LOAD(set_font_size, "cairo_set_font_size");
    WL_CAIRO_LOAD(text_extents, "cairo_text_extents");
    WL_CAIRO_LOAD(set_source_rgba, "cairo_set_source_rgba");
    WL_CAIRO_LOAD(move_to, "cairo_move_to");
    WL_CAIRO_LOAD(show_text, "cairo_show_text");
    WL_CAIRO_LOAD(surface_flush, "cairo_surface_flush");
    WL_CAIRO_LOAD(destroy, "cairo_destroy");
    WL_CAIRO_LOAD(surface_destroy, "cairo_surface_destroy");
#undef WL_CAIRO_LOAD
    state = 1;
    return 1;
fail:
    dlclose(g_cairo.lib);
    g_cairo.lib = NULL;
    return 0;
}

int palwl_text_measure(const void *text_desc, int size) {
    int len = desc_len(text_desc);
    char *text;
    wl_cairo_text_extents ext;
    if (len <= 0) return 0;
    if (!wl_load_cairo()) return len * (size > 8 ? size / 2 : 8);
    text = desc_to_c(text_desc);
    if (text == NULL) return len * 8;
    memset(&ext, 0, sizeof(ext));
    void *cr = g_cairo.create(NULL);
    if (cr == NULL) {
        free(text);
        return len * 8;
    }
    g_cairo.select_font_face(cr, "sans-serif", 0, 0);
    g_cairo.set_font_size(cr, (size > 0) ? (double)size : 16.0);
    g_cairo.text_extents(cr, text, &ext);
    g_cairo.destroy(cr);
    free(text);
    int w = (int)(ext.x_advance + 0.5);
    return w > 0 ? w : len * 8;
}

void palwl_text_draw(void *pixels, int width, int height, int stride,
    const void *text_desc, int x, int y) {
    char *text;
    uint32_t tc;
    if (pixels == NULL || width <= 0 || height <= 0 ||
            stride < width * 4 || desc_len(text_desc) <= 0) return;
    if (!wl_load_cairo()) return;
    text = desc_to_c(text_desc);
    if (text == NULL) return;

    /* Mark destination pixels opaque for Cairo OVER compositing. */
    for (int row = 0; row < height; ++row) {
        uint32_t *px = (uint32_t *)((unsigned char *)pixels +
            (size_t)row * (size_t)stride);
        for (int col = 0; col < width; ++col) px[col] |= 0xff000000u;
    }

    void *surface = g_cairo.create_for_data((unsigned char *)pixels, 0,
        width, height, stride); /* CAIRO_FORMAT_ARGB32 = 0 */
    if (surface == NULL) {
        free(text);
        goto restore_alpha;
    }
    void *cr = g_cairo.create(surface);
    if (cr == NULL) {
        g_cairo.surface_destroy(surface);
        free(text);
        goto restore_alpha;
    }
    g_cairo.select_font_face(cr, "sans-serif", 0, 0);
    g_cairo.set_font_size(cr, 16.0);
    tc = (uint32_t)palwl_theme_color(4);
    g_cairo.set_source_rgba(cr,
        (double)((tc >> 16) & 0xFFu) / 255.0,
        (double)((tc >> 8) & 0xFFu) / 255.0,
        (double)(tc & 0xFFu) / 255.0, 1.0);
    g_cairo.move_to(cr, (double)x, (double)(y + 13));
    g_cairo.show_text(cr, text);
    g_cairo.surface_flush(surface);
    g_cairo.destroy(cr);
    g_cairo.surface_destroy(surface);
    free(text);

restore_alpha:
    for (int row = 0; row < height; ++row) {
        uint32_t *px = (uint32_t *)((unsigned char *)pixels +
            (size_t)row * (size_t)stride);
        for (int col = 0; col < width; ++col) px[col] &= 0x00ffffffu;
    }
}

/* layout assertions */
#include <stddef.h>
_Static_assert(sizeof(palwl_event_output) == 32, "palwl_event_output must be 32 bytes");
_Static_assert(offsetof(palwl_event_output, type) == 0, "type offset");
_Static_assert(offsetof(palwl_event_output, window) == 8, "window offset");
_Static_assert(offsetof(palwl_event_output, x) == 16, "x offset");
_Static_assert(offsetof(palwl_event_output, y) == 20, "y offset");
_Static_assert(offsetof(palwl_event_output, key) == 24, "key offset");
_Static_assert(offsetof(palwl_event_output, button) == 28, "button offset");
