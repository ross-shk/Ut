#import <Cocoa/Cocoa.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct {
    NSWindow *window;
    NSImageView *imageView;
    int width;
    int height;
    char *title;
} cwin_t;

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

static NSApplication *g_app = nil;
static int g_initialized = 0;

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
        width <= 0 || height <= 0 || stride < width) return;
    @autoreleasepool {
        if (w->imageView == nil) {
            NSImageView *imageView = [[NSImageView alloc] initWithFrame:[w->window frame]];
            [imageView setImageScaling:NSImageScaleAxesIndependently];
            [w->window setContentView:imageView];
            w->imageView = imageView;
        }
        NSBitmapImageRep *rep = [[NSBitmapImageRep alloc]
            initWithBitmapDataPlanes:(unsigned char **)&pixels
            pixelsWide:width pixelsHigh:height
            bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES
            isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace
            bytesPerRow:stride * 4 bitsPerPixel:32];
        NSImage *image = [[NSImage alloc] initWithSize:NSMakeSize(width, height)];
        [image addRepresentation:rep];
        [w->imageView setImage:image];
        [w->imageView setNeedsDisplay:YES];
        [w->window displayIfNeeded];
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

int palc_poll_event(void *event_ptr) {
    (void)event_ptr;
    @autoreleasepool {
        palc_init();
        return palc_pump_event([NSDate distantPast]);
    }
}

int palc_wait_event(void *event_ptr, int timeout) {
    (void)event_ptr;
    @autoreleasepool {
        palc_init();
        if (timeout <= 0) {
            int rc = palc_pump_event([NSDate distantPast]);
            if (rc == 0) usleep(1000);
            return rc;
        }
        NSDate *until = [NSDate dateWithTimeIntervalSinceNow:
            (NSTimeInterval)timeout / 1000.0];
        return palc_pump_event(until);
    }
}

long long palc_now_ms(void) {
    return (long long)([[NSDate date] timeIntervalSince1970] * 1000.0);
}

void palc_quit(void) {
    /* Keep the process alive for test harnesses; X11 backend uses a no-op. */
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
    (void)pixels; (void)width; (void)height; (void)stride;
    (void)text_desc; (void)x; (void)y;
}
