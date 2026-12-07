#import <Cocoa/Cocoa.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

/* Event queue structures matching headless PAL */
typedef struct pal_event {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
    struct pal_event *next;
} pal_event_t;

typedef struct {
    pal_event_t *head;
    pal_event_t *tail;
    long long clock;
    int quit_flag;
} pal_state_t;

static pal_state_t g_pal = {0};

static NSApplication *g_app = nil;
static int g_initialized = 0;

typedef struct {
    NSWindow *window;
    NSImageView *imageView;
    int width;
    int height;
    char *title;
    int needs_paint;
} cwin_t;

/* Event type constants (matching UEVENT_*) */
#define PAL_EVENT_PAINT 1
#define PAL_EVENT_QUIT 2
#define PAL_EVENT_RESIZE 3
#define PAL_EVENT_KEY 4
#define PAL_EVENT_MOUSE 5
#define PAL_EVENT_TIMER 6
#define PAL_EVENT_CLOSE 7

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

static NSString *desc_to_nsstring(const void *desc) {
    int len = desc_len(desc);
    return [[NSString alloc] initWithBytes:desc_data(desc)
                                    length:(NSUInteger)len
                                  encoding:NSUTF8StringEncoding];
}

static void pal_enqueue_event(int type, void *window, int x, int y, int key, int button) {
    pal_event_t *ev = (pal_event_t *)calloc(1, sizeof(pal_event_t));
    if (ev == NULL) return;
    ev->type = type;
    ev->window = window;
    ev->x = x;
    ev->y = y;
    ev->key = key;
    ev->button = button;
    ev->next = NULL;

    if (g_pal.tail == NULL) {
        g_pal.head = ev;
    } else {
        g_pal.tail->next = ev;
    }
    g_pal.tail = ev;
}

static int pal_dequeue_event(void *event_ptr) {
    if (g_pal.head == NULL) return 0;

    pal_event_t *ev = g_pal.head;
    g_pal.head = ev->next;
    if (g_pal.head == NULL) g_pal.tail = NULL;

    int *out = (int *)event_ptr;
    out[0] = ev->type;
    out[1] = ev->pad;
    *(void **)(out + 2) = ev->window;
    out[4] = ev->x;
    out[5] = ev->y;
    out[6] = ev->key;
    out[7] = ev->button;

    free(ev);
    return 1;
}

static int palc_pump_event(NSDate *until) {
    NSEvent *event = [NSApp nextEventMatchingMask:NSEventMaskAny
                                         untilDate:until
                                            inMode:NSDefaultRunLoopMode
                                           dequeue:YES];
    if (event == nil) {
        [NSApp updateWindows];
        return 0;
    }
    [NSApp sendEvent:event];
    [NSApp updateWindows];
    return 1;
}

int palc_init(void) {
    @autoreleasepool {
        if (g_initialized) return 0;
        g_app = [NSApplication sharedApplication];
        [g_app setActivationPolicy:NSApplicationActivationPolicyRegular];
        [g_app finishLaunching];
        g_initialized = 1;
    }
    return 0;
}

void *palc_create_window(const void *title_desc, int width, int height, int flags) {
    (void)flags;
    palc_init();
    @autoreleasepool {
        cwin_t *w = (cwin_t *)calloc(1, sizeof(cwin_t));
        if (w == NULL) return NULL;
        w->width = width;
        w->height = height;
        w->title = desc_to_c(title_desc);
        NSRect frame = NSMakeRect(0, 0, (CGFloat)width, (CGFloat)height);
        NSUInteger style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable |
            NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable;
        NSWindow *window = [[NSWindow alloc] initWithContentRect:frame
            styleMask:style backing:NSBackingStoreBuffered defer:NO];
        [window setReleasedWhenClosed:NO];
        [window center];
        if (w->title != NULL) [window setTitle:desc_to_nsstring(title_desc)];
        w->window = window;
        w->imageView = nil;
        w->needs_paint = 1;
        return w;
    }
}

void palc_show_window(void *p) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL || w->window == nil) return;
    @autoreleasepool {
        palc_init();
        [w->window makeKeyAndOrderFront:nil];
        [NSApp activateIgnoringOtherApps:YES];
        [w->window displayIfNeeded];
        w->needs_paint = 1;
        pal_enqueue_event(PAL_EVENT_PAINT, w, 0, 0, 0, 0);
    }
}

void palc_hide_window(void *p) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL || w->window == nil) return;
    @autoreleasepool {
        [w->window orderOut:nil];
    }
}

void palc_set_title(void *p, const void *title_desc) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL) return;
    free(w->title);
    w->title = desc_to_c(title_desc);
    if (w->window != nil) {
        @autoreleasepool {
            [w->window setTitle:desc_to_nsstring(title_desc)];
        }
    }
}

void palc_present(void *pixels, int width, int height, int stride, void *p) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL || w->window == nil || pixels == NULL ||
        width <= 0 || height <= 0 || stride < width * 4) return;
    @autoreleasepool {
        if (w->imageView == nil) {
            NSImageView *imageView = [[NSImageView alloc]
                initWithFrame:NSMakeRect(0, 0, (CGFloat)width, (CGFloat)height)];
            [imageView setImageScaling:NSImageScaleAxesIndependently];
            [imageView setAutoresizingMask:NSViewWidthSizable | NSViewHeightSizable];
            [w->window setContentView:imageView];
            w->imageView = imageView;
        }
        NSBitmapImageRep *rep = [[NSBitmapImageRep alloc]
            initWithBitmapDataPlanes:NULL
            pixelsWide:width pixelsHigh:height
            bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES
            isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace
            bytesPerRow:width * 4 bitsPerPixel:32];
        unsigned char *dst = [rep bitmapData];
        if (dst == NULL) return;
        const uint32_t *src = (const uint32_t *)pixels;
        int src_stride = stride / 4;
        for (int yy = 0; yy < height; yy++) {
            for (int xx = 0; xx < width; xx++) {
                uint32_t c = src[yy * src_stride + xx];
                unsigned char *d = dst + (yy * width + xx) * 4;
                d[0] = (unsigned char)((c >> 16) & 0xFF);
                d[1] = (unsigned char)((c >> 8) & 0xFF);
                d[2] = (unsigned char)(c & 0xFF);
                d[3] = 255;
            }
        }
        NSImage *image = [[NSImage alloc] initWithSize:NSMakeSize(width, height)];
        [image addRepresentation:rep];
        [w->imageView setImage:image];
        [w->imageView setNeedsDisplay:YES];
        [w->window displayIfNeeded];
        w->needs_paint = 0;
    }
}

int palc_poll_event(void *event_ptr) {
    (void)event_ptr;
    @autoreleasepool {
        palc_init();
        if (pal_dequeue_event(event_ptr)) return 1;

        int rc = palc_pump_event([NSDate distantPast]);
        if (rc == 0) return 0;

        return pal_dequeue_event(event_ptr);
    }
}

int palc_wait_event(void *event_ptr, int timeout) {
    (void)event_ptr;
    @autoreleasepool {
        palc_init();
        if (pal_dequeue_event(event_ptr)) return 1;

        if (timeout <= 0) {
            int rc = palc_pump_event([NSDate distantPast]);
            if (rc == 0) usleep(1000);
            return pal_dequeue_event(event_ptr);
        }
        NSDate *until = [NSDate dateWithTimeIntervalSinceNow:
            (NSTimeInterval)timeout / 1000.0];
        palc_pump_event(until);
        return pal_dequeue_event(event_ptr);
    }
}

long long palc_now_ms(void) {
    return (long long)([[NSDate date] timeIntervalSince1970] * 1000.0);
}

void palc_quit(void) {
    g_pal.quit_flag = 1;
    pal_enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
}

void palc_destroy_window(void *p) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL) return;
    w->imageView = nil;
    w->window = nil;
    free(w->title);
    free(w);
}

int palc_text_measure(const void *text_desc, int size) {
    (void)size;
    return desc_len(text_desc) * 8;
}

void palc_text_draw(void *pixels, int width, int height, int stride,
    const void *text_desc, int x, int y) {
    if (pixels == NULL || width <= 0 || height <= 0 ||
        stride < width * 4 || desc_len(text_desc) <= 0) return;
    @autoreleasepool {
        NSString *text = desc_to_nsstring(text_desc);
        if (text == nil) return;
        size_t bytes = (size_t)width * (size_t)height * 4;
        unsigned char *buf = (unsigned char *)calloc(bytes, 1);
        if (buf == NULL) return;
        CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
        CGContextRef cg = CGBitmapContextCreate(buf, (size_t)width,
            (size_t)height, 8, (size_t)width * 4, cs,
            kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big);
        CGColorSpaceRelease(cs);
        if (cg == NULL) {
            free(buf);
            return;
        }
        NSGraphicsContext *gc = [NSGraphicsContext
            graphicsContextWithCGContext:cg flipped:NO];
        [NSGraphicsContext saveGraphicsState];
        [NSGraphicsContext setCurrentContext:gc];
        NSDictionary *attrs = @{
            NSFontAttributeName: [NSFont systemFontOfSize:14],
            NSForegroundColorAttributeName: [NSColor blackColor]
        };
        [text drawAtPoint:NSMakePoint((CGFloat)x,
            (CGFloat)(height - y - 16)) withAttributes:attrs];
        [NSGraphicsContext restoreGraphicsState];
        CGContextRelease(cg);

        uint32_t *dst = (uint32_t *)pixels;
        int dst_stride = stride / 4;
        for (int yy = 0; yy < height; yy++) {
            for (int xx = 0; xx < width; xx++) {
                size_t si = ((size_t)yy * (size_t)width + (size_t)xx) * 4;
                int a = buf[si + 3];
                if (a == 0) continue;
                int sr = buf[si + 0];
                int sg = buf[si + 1];
                int sb = buf[si + 2];
                uint32_t dc = dst[yy * dst_stride + xx];
                int dr = (int)((dc >> 16) & 0xFF);
                int dg = (int)((dc >> 8) & 0xFF);
                int db = (int)(dc & 0xFF);
                int r = (sr * a + dr * (255 - a)) / 255;
                int g = (sg * a + dg * (255 - a)) / 255;
                int b = (sb * a + db * (255 - a)) / 255;
                dst[yy * dst_stride + xx] =
                    ((uint32_t)r << 16) | ((uint32_t)g << 8) | (uint32_t)b;
            }
        }
        free(buf);
    }
}