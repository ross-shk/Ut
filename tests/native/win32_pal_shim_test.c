#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    int type;
    int pad;
    void *window;
    int x;
    int y;
    int key;
    int button;
} pal_event_output;

typedef struct {
    int length;
    char bytes[17];
} test_string;

void *palw_create_window(const void *, int, int, int);
void palw_show_window(void *);
void palw_set_title(void *, const void *);
void palw_present(void *, int, int, int, void *);
int palw_poll_event(void *);
int palw_wait_event(void *, int);
void palw_quit(void);
void palw_destroy_window(void *);

static test_string title = {16, "Ut PAL shim test"};

static BOOL CALLBACK find_ut_window(HWND hwnd, LPARAM result) {
    wchar_t class_name[32];
    wchar_t window_title[64];
    GetWindowTextW(hwnd, window_title, 64);
    if (GetClassNameW(hwnd, class_name, 32) > 0 &&
            wcscmp(class_name, L"UtPalWindow") == 0) {
        if (wcscmp(window_title, L"Ut PAL shim test") == 0) {
            *(HWND *)result = hwnd;
            return FALSE;
        }
    }
    return TRUE;
}

static int fail(const char *message) {
    fprintf(stderr, "FAIL win32 shim: %s\n", message);
    return 1;
}

static int test_initial_title(void) {
    void *window = palw_create_window(&title, 64, 64, 0);
    HWND hwnd = NULL;
    if (window == NULL) return fail("initial-title window creation failed");
    EnumWindows(find_ut_window, (LPARAM)&hwnd);
    palw_destroy_window(window);
    if (hwnd == NULL) return fail("initial window title was not retained");
    return 0;
}

static int test_destroy_purges_events(void) {
    void *window = palw_create_window(&title, 64, 64, 0);
    pal_event_output event;
    if (window == NULL) return fail("window creation failed");
    palw_show_window(window);
    palw_destroy_window(window);
    if (palw_poll_event(&event) != 0) {
        return fail("destroyed window left a queued event");
    }
    return 0;
}

static int test_padded_present(void) {
    const int width = 64;
    const int height = 64;
    const int stride = width * 4 + 16;
    unsigned char *pixels = (unsigned char *)calloc((size_t)stride * height, 1);
    void *window;
    HWND hwnd;
    HDC hdc;
    COLORREF top;
    COLORREF bottom;
    int x;
    int y;
    int rc = 1;
    if (pixels == NULL) return fail("test allocation failed");
    for (y = 0; y < height; ++y) {
        for (x = 0; x < width; ++x) {
            unsigned char *pixel = pixels + y * stride + x * 4;
            pixel[0] = 0;
            pixel[1] = y < height / 2 ? 0 : 255;
            pixel[2] = y < height / 2 ? 255 : 0;
            pixel[3] = 255;
        }
    }
    window = palw_create_window(&title, width, height, 0);
    if (window == NULL) {
        free(pixels);
        return fail("raster window creation failed");
    }
    palw_show_window(window);
    palw_set_title(window, &title);
    palw_present(pixels, width, height, stride, window);
    hwnd = NULL;
    EnumWindows(find_ut_window, (LPARAM)&hwnd);
    if (hwnd == NULL) {
        palw_destroy_window(window);
        free(pixels);
        return fail("native raster window not found");
    }
    hdc = GetDC(hwnd);
    if (hdc == NULL) {
        palw_destroy_window(window);
        free(pixels);
        return fail("GetDC failed");
    }
    top = GetPixel(hdc, width / 2, height / 2 - 1);
    bottom = GetPixel(hdc, width / 2, height / 2);
    ReleaseDC(hwnd, hdc);
    if (top != RGB(255, 0, 0) || bottom != RGB(0, 255, 0)) {
        fprintf(stderr, "FAIL win32 shim: padded raster colors top=%08lx bottom=%08lx\n",
            (unsigned long)top, (unsigned long)bottom);
        goto cleanup;
    }
    rc = 0;
cleanup:
    palw_destroy_window(window);
    free(pixels);
    return rc;
}

static DWORD WINAPI quit_from_thread(void *unused) {
    (void)unused;
    Sleep(100);
    palw_quit();
    return 0;
}

static int test_cross_thread_quit_wakes_wait(void) {
    void *window = palw_create_window(&title, 64, 64, 0);
    HANDLE thread;
    pal_event_output event;
    ULONGLONG started;
    ULONGLONG elapsed;
    if (window == NULL) return fail("quit window creation failed");
    while (palw_poll_event(&event)) {
    }
    thread = CreateThread(NULL, 0, quit_from_thread, NULL, 0, NULL);
    if (thread == NULL) {
        palw_destroy_window(window);
        return fail("CreateThread failed");
    }
    started = GetTickCount64();
    (void)palw_wait_event(&event, 2000);
    elapsed = GetTickCount64() - started;
    WaitForSingleObject(thread, INFINITE);
    CloseHandle(thread);
    palw_destroy_window(window);
    if (elapsed >= 1000) {
        fprintf(stderr, "FAIL win32 shim: cross-thread quit woke wait after %llums\n",
            (unsigned long long)elapsed);
        return 1;
    }
    return 0;
}

int main(void) {
    if (test_initial_title() != 0) return 1;
    if (test_destroy_purges_events() != 0) return 1;
    if (test_padded_present() != 0) return 1;
    if (test_cross_thread_quit_wakes_wait() != 0) return 1;
    puts("PASS win32 shim: initial title, destroy cleanup, padded raster, cross-thread quit");
    return 0;
}
