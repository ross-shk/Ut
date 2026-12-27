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

typedef struct cwin_t cwin_t;
@class PalContentView;
@class PalWindowDelegate;

struct cwin_t {
    NSWindow *window;
    PalContentView *view;
    PalWindowDelegate *delegate;
    int width;
    int height;
    char *title;
    int needs_paint;
};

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
    pal_event_t *ev;
    int *out;
    if (event_ptr == NULL || g_pal.head == NULL) return 0;

    ev = g_pal.head;
    g_pal.head = ev->next;
    if (g_pal.head == NULL) g_pal.tail = NULL;

    out = (int *)event_ptr;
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

static void pal_purge_window(void *window) {
    pal_event_t *ev = g_pal.head;
    pal_event_t *prev = NULL;
    while (ev != NULL) {
        pal_event_t *next = ev->next;
        if (ev->window == window) {
            free(ev);
            if (prev == NULL) g_pal.head = next;
            else prev->next = next;
            if (g_pal.tail == ev) g_pal.tail = prev;
        } else {
            prev = ev;
        }
        ev = next;
    }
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

long long palc_now_ms(void);

@interface PalContentView : NSImageView
@property (nonatomic, assign) void *owner;
@end

static void pal_send_mouse(PalContentView *view, NSEvent *ev,
        int key, int button) {
    cwin_t *w = (cwin_t *)view.owner;
    NSPoint pt;
    if (w == NULL) return;
    pt = [view convertPoint:[ev locationInWindow] fromView:nil];
    pal_enqueue_event(PAL_EVENT_MOUSE, w, (int)pt.x, (int)pt.y, key, button);
}

static void pal_send_keys(PalContentView *view, NSEvent *ev) {
    cwin_t *w = (cwin_t *)view.owner;
    NSString *chars = [ev characters];
    NSUInteger i;
    NSUInteger n;
    if (w == NULL || chars == nil) return;
    n = [chars length];
    for (i = 0; i < n; ++i) {
        int ch = (int)[chars characterAtIndex:i];
        if (ch == 127) ch = 8;
        if ((ch >= 32 && ch < 127) || ch == 8 || ch == 13 || ch == 27)
            pal_enqueue_event(PAL_EVENT_KEY, w, 2, 0, ch, 0);
    }
}

@implementation PalContentView
- (BOOL)isFlipped {
    return YES;
}

- (BOOL)acceptsFirstResponder {
    return YES;
}

- (BOOL)acceptsFirstMouse:(NSEvent *)event {
    (void)event;
    return YES;
}

- (void)drawRect:(NSRect)rect {
    if ([self image] == nil) {
        [[NSColor colorWithCalibratedRed:0.96 green:0.96 blue:0.96 alpha:1.0] setFill];
        NSRectFill(rect);
    } else {
        [super drawRect:rect];
    }
}

- (void)mouseDown:(NSEvent *)event {
    pal_send_mouse(self, event, 1, 1);
}

- (void)mouseUp:(NSEvent *)event {
    pal_send_mouse(self, event, 0, 1);
}

- (void)mouseDragged:(NSEvent *)event {
    pal_send_mouse(self, event, 1, 1);
}

- (void)rightMouseDown:(NSEvent *)event {
    pal_send_mouse(self, event, 1, 2);
}

- (void)rightMouseUp:(NSEvent *)event {
    pal_send_mouse(self, event, 0, 2);
}

- (void)rightMouseDragged:(NSEvent *)event {
    pal_send_mouse(self, event, 1, 2);
}

- (void)keyDown:(NSEvent *)event {
    pal_send_keys(self, event);
}
@end

@interface PalWindowDelegate : NSObject <NSWindowDelegate>
@property (nonatomic, assign) void *owner;
@end

@implementation PalWindowDelegate
- (BOOL)windowShouldClose:(NSWindow *)sender {
    cwin_t *w = (cwin_t *)self.owner;
    (void)sender;
    if (w != NULL)
        pal_enqueue_event(PAL_EVENT_CLOSE, w, 0, 0, 0, 0);
    return NO;
}

- (void)windowDidResize:(NSNotification *)notification {
    NSWindow *win = (NSWindow *)[notification object];
    cwin_t *w = (cwin_t *)self.owner;
    NSSize sz;
    if (w == NULL || win == nil) return;
    sz = [[win contentView] bounds].size;
    w->width = (int)sz.width;
    w->height = (int)sz.height;
    pal_enqueue_event(PAL_EVENT_RESIZE, w, w->width, w->height, 0, 0);
}
@end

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
        PalContentView *view = [[PalContentView alloc] initWithFrame:frame];
        PalWindowDelegate *delegate = [[PalWindowDelegate alloc] init];
        [window setReleasedWhenClosed:NO];
        [window center];
        if (w->title != NULL) [window setTitle:desc_to_nsstring(title_desc)];

        [view setImageScaling:NSImageScaleAxesIndependently];
        [view setAutoresizingMask:NSViewWidthSizable | NSViewHeightSizable];
        view.owner = w;
        [window setContentView:view];

        delegate.owner = w;
        [window setDelegate:delegate];

        w->window = window;
        w->view = view;
        w->delegate = delegate;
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
        if (w->view != nil) [w->window makeFirstResponder:w->view];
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
        if (w->view != nil) {
            [w->view setImage:image];
            [w->view setNeedsDisplay:YES];
            [w->window displayIfNeeded];
        }
        w->needs_paint = 0;
    }
}

int palc_poll_event(void *event_ptr) {
    @autoreleasepool {
        int pumped = 0;
        palc_init();
        if (pal_dequeue_event(event_ptr)) return 1;
        while (pumped < 64 && palc_pump_event([NSDate distantPast])) {
            pumped++;
            if (pal_dequeue_event(event_ptr)) return 1;
        }
        return pal_dequeue_event(event_ptr);
    }
}

int palc_wait_event(void *event_ptr, int timeout) {
    @autoreleasepool {
        long long deadline;
        palc_init();
        if (pal_dequeue_event(event_ptr)) return 1;
        if (timeout <= 0 || g_pal.quit_flag) return 0;
        deadline = palc_now_ms() + (long long)timeout;
        while (palc_now_ms() < deadline) {
            long long remain = deadline - palc_now_ms();
            NSDate *until;
            if (remain > 25) remain = 25;
            until = [NSDate dateWithTimeIntervalSinceNow:
                (NSTimeInterval)remain / 1000.0];
            palc_pump_event(until);
            if (pal_dequeue_event(event_ptr)) return 1;
        }
        return pal_dequeue_event(event_ptr);
    }
}

long long palc_now_ms(void) {
    return (long long)([[NSDate date] timeIntervalSince1970] * 1000.0);
}

void palc_quit(void) {
    if (!g_pal.quit_flag) {
        g_pal.quit_flag = 1;
        pal_enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
}

void palc_inject_event(int type, void *window, int x, int y, int key, int button) {
    pal_enqueue_event(type, window, x, y, key, button);
}

void palc_destroy_window(void *p) {
    cwin_t *w = (cwin_t *)p;
    if (w == NULL) return;
    @autoreleasepool {
        pal_purge_window(w);
        if (w->view != nil) w->view.owner = nil;
        if (w->delegate != nil) w->delegate.owner = nil;
        if (w->window != nil) {
            [w->window setDelegate:nil];
            [w->window close];
        }
        w->view = nil;
        w->delegate = nil;
        w->window = nil;
        free(w->title);
        free(w);
    }
}

static uint32_t palc_mix_rgb(uint32_t fg, uint32_t bg,
        unsigned int num, unsigned int den) {
    unsigned int ar = (fg >> 16) & 0xFFu, ag = (fg >> 8) & 0xFFu, ab = fg & 0xFFu;
    unsigned int br = (bg >> 16) & 0xFFu, bg_g = (bg >> 8) & 0xFFu, bb = bg & 0xFFu;
    unsigned int r = (ar * num + br * (den - num)) / den;
    unsigned int g = (ag * num + bg_g * (den - num)) / den;
    unsigned int b = (ab * num + bb * (den - num)) / den;
    return (r << 16) | (g << 8) | b;
}

static uint32_t palc_ns_color_over(NSColor *color, uint32_t backdrop) {
    NSColor *srgb;
    CGFloat r = 0.0, g = 0.0, b = 0.0, a = 1.0;
    unsigned int br, bg, bb, rr, gg, bb2;
    if (color == nil) return backdrop;
    srgb = [color colorUsingColorSpace:[NSColorSpace sRGBColorSpace]];
    if (srgb == nil) return backdrop;
    if (![srgb getRed:&r green:&g blue:&b alpha:&a]) return backdrop;
    if (a < 0.0) a = 0.0;
    if (a > 1.0) a = 1.0;
    br = (backdrop >> 16) & 0xFFu;
    bg = (backdrop >> 8) & 0xFFu;
    bb = backdrop & 0xFFu;
    rr = (unsigned int)(r * 255.0 * a + (double)br * (1.0 - a) + 0.5);
    gg = (unsigned int)(g * 255.0 * a + (double)bg * (1.0 - a) + 0.5);
    bb2 = (unsigned int)(b * 255.0 * a + (double)bb * (1.0 - a) + 0.5);
    return (rr << 16) | (gg << 8) | bb2;
}

static int palc_is_dark(void) {
    int dark = 0;
    @autoreleasepool {
        if (@available(macOS 10.14, *)) {
            if (NSApp != nil && [NSApp effectiveAppearance] != nil) {
                NSAppearanceName best = [[NSApp effectiveAppearance]
                    bestMatchFromAppearancesWithNames:@[
                        NSAppearanceNameAqua, NSAppearanceNameDarkAqua
                    ]];
                if ([best isEqualToString:NSAppearanceNameDarkAqua]) dark = 1;
            }
        }
    }
    return dark;
}

int palc_theme_color(int role) {
    uint32_t win_bg, input_bg, accent, text_c;
    @autoreleasepool {
        switch (role) {
            case 0:
                return (int)palc_ns_color_over([NSColor windowBackgroundColor],
                    0xEFEFEFu);
            case 1:
                win_bg = palc_ns_color_over([NSColor windowBackgroundColor],
                    0xEFEFEFu);
                return (int)palc_ns_color_over([NSColor controlBackgroundColor],
                    win_bg);
            case 2:
                win_bg = palc_ns_color_over([NSColor windowBackgroundColor],
                    0xEFEFEFu);
                if (@available(macOS 10.14, *)) {
                    return (int)palc_ns_color_over([NSColor separatorColor],
                        win_bg);
                }
                return (int)palc_ns_color_over([NSColor gridColor], win_bg);
            case 3:
                return (int)palc_ns_color_over([NSColor textBackgroundColor],
                    0xFFFFFFu);
            case 4:
                if (@available(macOS 10.14, *)) {
                    return (int)palc_ns_color_over([NSColor labelColor],
                        0x1E1E1Eu);
                }
                return (int)palc_ns_color_over([NSColor textColor], 0x1E1E1Eu);
            case 5:
                if (@available(macOS 10.14, *)) {
                    return (int)palc_ns_color_over([NSColor controlAccentColor],
                        0x007AFFu);
                }
                return 0x007AFFu;
            case 6:
                accent = (uint32_t)palc_theme_color(5);
                input_bg = (uint32_t)palc_theme_color(3);
                return (int)palc_mix_rgb(accent, input_bg,
                    palc_is_dark() ? 2u : 1u, 5u);
            case 7:
                text_c = (uint32_t)palc_theme_color(4);
                input_bg = (uint32_t)palc_theme_color(3);
                return (int)palc_mix_rgb(text_c, input_bg, 1u, 5u);
            case 8:
                win_bg = (uint32_t)palc_theme_color(0);
                if (@available(macOS 10.14, *)) {
                    return (int)palc_ns_color_over(
                        [NSColor secondaryLabelColor], win_bg);
                }
                return (int)palc_ns_color_over([NSColor secondaryTextColor],
                    win_bg);
            default:
                return 0;
        }
    }
}

int palc_theme_metric(int metric) {
    switch (metric) {
        case 1:
            return 2; /* macOS style family */
        case 2:
            return 6; /* corner radius in pixels */
        case 3:
            return palc_is_dark();
        default:
            return 0;
    }
}

int palc_text_measure(const void *text_desc, int size) {
    int result = 0;
    int len = desc_len(text_desc);
    if (size <= 0) size = 16;
    @autoreleasepool {
        NSString *text = desc_to_nsstring(text_desc);
        if (text != nil) {
            NSDictionary *attrs = @{
                NSFontAttributeName: [NSFont systemFontOfSize:(CGFloat)size]
            };
            NSSize sz = [text sizeWithAttributes:attrs];
            result = (int)(sz.width + 0.99);
        }
    }
    return result > 0 ? result : len * (size > 8 ? size / 2 : 8);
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
        uint32_t tc = (uint32_t)palc_theme_color(4);
        NSGraphicsContext *gc = [NSGraphicsContext
            graphicsContextWithCGContext:cg flipped:NO];
        [NSGraphicsContext saveGraphicsState];
        [NSGraphicsContext setCurrentContext:gc];
        NSDictionary *attrs = @{
            NSFontAttributeName: [NSFont systemFontOfSize:16],
            NSForegroundColorAttributeName: [NSColor
                colorWithSRGBRed:(CGFloat)((tc >> 16) & 0xFFu) / 255.0
                green:(CGFloat)((tc >> 8) & 0xFFu) / 255.0
                blue:(CGFloat)(tc & 0xFFu) / 255.0 alpha:1.0]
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
