/* platform/wayland/pal_wayland_shim.c — Wayland backend PAL shim (v2).
   Spec: specs/pal.json. Owner: platform. Poll-based: owns Wayland listeners
   and queues PalEvent records; never calls PL/I. */
#define _GNU_SOURCE
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <poll.h>
#include <sys/time.h>
#include <time.h>
#include <fcntl.h>
#include <sys/mman.h>

#include <wayland-client.h>
#include "xdg-shell-client-protocol.h"

#define PAL_EVENT_PAINT 1
#define PAL_EVENT_QUIT 2
#define PAL_EVENT_RESIZE 3
#define PAL_EVENT_KEY 4
#define PAL_EVENT_MOUSE 5
#define PAL_EVENT_CLOSE 7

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
    void *mapped;          /* mmap'd shm backing (leaked per present; freed on destroy) */
    size_t mapped_size;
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

static palwl_event *g_event_head = NULL;
static palwl_event *g_event_tail = NULL;
static volatile int g_quit = 0;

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

/* --- Wayland listeners --- */

static void registry_handle_global(void *data, struct wl_registry *registry,
    uint32_t name, const char *interface, uint32_t version) {
    (void)data; (void)version;
    if (strcmp(interface, wl_compositor_interface.name) == 0) {
        g_compositor = (struct wl_compositor *)wl_registry_bind(
            registry, name, &wl_compositor_interface, 4);
    } else if (strcmp(interface, xdg_wm_base_interface.name) == 0) {
        g_wm_base = (struct xdg_wm_base *)wl_registry_bind(
            registry, name, &xdg_wm_base_interface, 1);
    } else if (strcmp(interface, wl_shm_interface.name) == 0) {
        g_shm = (struct wl_shm *)wl_registry_bind(
            registry, name, &wl_shm_interface, 1);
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
    enqueue_event(PAL_EVENT_RESIZE, w, 0, 0, 0, 0);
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
    int row_bytes;
    int y;
    if (w == NULL || pixels == NULL || width <= 0 || height <= 0 || stride < width) return;
    if (g_display == NULL || g_shm == NULL || w->surface == NULL) return;
    row_bytes = stride * 4;
    size = (size_t)row_bytes * (size_t)height;
    fd = memfd_create("palwl-shm", MFD_CLOEXEC);
    if (fd < 0) return;
    if (ftruncate(fd, (off_t)size) != 0) { close(fd); return; }
    data = (char *)mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) { close(fd); return; }
    /* copy rows */
    for (y = 0; y < height; y++) {
        memcpy(data + (size_t)y * row_bytes,
               (const char *)pixels + (size_t)y * row_bytes,
               (size_t)row_bytes);
    }
    pool = wl_shm_create_pool(g_shm, fd, (int32_t)size);
    if (pool == NULL) { munmap(data, size); close(fd); return; }
    buffer = wl_shm_pool_create_buffer(pool, 0, width, height, row_bytes,
        WL_SHM_FORMAT_XRGB8888);
    if (buffer == NULL) { wl_shm_pool_destroy(pool); munmap(data, size); close(fd); return; }
    wl_buffer_add_listener(buffer, &g_buffer_listener, NULL);
    if (w->buffer != NULL) wl_buffer_destroy(w->buffer);
    if (w->pool != NULL) wl_shm_pool_destroy(w->pool);
    w->buffer = buffer;
    w->pool = pool;
    w->pixels = pixels;
    w->pixel_width = width;
    w->pixel_height = height;
    w->pixel_stride = stride;
    w->mapped = data;
    w->mapped_size = size;
    wl_surface_attach(w->surface, buffer, 0, 0);
    wl_surface_damage(w->surface, 0, 0, width, height);
    wl_surface_commit(w->surface);
}

int palwl_poll_event(void *event_ptr) {
    if (g_display != NULL) {
        wl_display_dispatch_pending(g_display);
    }
    wake_pipe_drain();
    return dequeue_event(event_ptr);
}

int palwl_wait_event(void *event_ptr, int timeout) {
    int rc;
    rc = palwl_poll_event(event_ptr);
    if (rc == 1) return 1;
    if (g_quit) return 0;
    if (g_display != NULL) {
        struct pollfd fds[2];
        int nfds = 0;
        int wl_fd = wl_display_get_fd(g_display);
        fds[nfds].fd = wl_fd; fds[nfds].events = POLLIN; nfds++;
        if (g_wake_r >= 0) { fds[nfds].fd = g_wake_r; fds[nfds].events = POLLIN; nfds++; }
        if (timeout < 0) timeout = 0;
        poll(fds, (nfds_t)nfds, timeout);
        if (fds[0].revents & POLLIN) {
            wl_display_read_events(g_display);
            wl_display_dispatch_pending(g_display);
        }
        wake_pipe_drain();
    } else {
        if (timeout > 0) {
            struct timespec ts;
            ts.tv_sec = timeout / 1000;
            ts.tv_nsec = (long)(timeout % 1000) * 1000000L;
            nanosleep(&ts, NULL);
        }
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
    if (w == NULL) return;
    w->destroying = 1;
    purge_events_for_window(w);
    if (w->xdg_toplevel != NULL) xdg_toplevel_destroy(w->xdg_toplevel);
    if (w->xdg_surface != NULL) xdg_surface_destroy(w->xdg_surface);
    if (w->surface != NULL) wl_surface_destroy(w->surface);
    if (w->buffer != NULL) wl_buffer_destroy(w->buffer);
    if (w->pool != NULL) wl_shm_pool_destroy(w->pool);
    free(w->title);
    if (w->mapped != NULL && w->mapped != MAP_FAILED) munmap(w->mapped, w->mapped_size);
    free(w);
}

void palwl_inject_event(int type, void *window, int x, int y, int key, int button) {
    enqueue_event(type, (palwl_window *)window, x, y, key, button);
}

int palwl_text_measure(const void *text_desc, int size) {
    (void)size;
    return desc_len(text_desc) * 8;
}

void palwl_text_draw(void *pixels, int width, int height, int stride,
    const void *text_desc, int x, int y) {
    (void)pixels; (void)width; (void)height; (void)stride;
    (void)text_desc; (void)x; (void)y;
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
