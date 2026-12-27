#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <windowsx.h>

#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#define PAL_EVENT_PAINT 1
#define PAL_EVENT_QUIT 2
#define PAL_EVENT_RESIZE 3
#define PAL_EVENT_KEY 4
#define PAL_EVENT_MOUSE 5
#define PAL_EVENT_CLOSE 7

typedef struct palw_window {
    HWND hwnd;
    int width;
    int height;
    int destroying;
    char *title;
    unsigned char *pixels;
    int pixel_width;
    int pixel_height;
    int pixel_stride;
} palw_window;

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

static HINSTANCE g_instance;
static ATOM g_window_class;
static pal_event *g_event_head;
static pal_event *g_event_tail;
static volatile LONG g_quit;
static int g_quit_reported;
static DWORD g_gui_thread;
static UINT g_quit_message;

static int quit_requested(void) {
    return InterlockedCompareExchange(&g_quit, 0, 0) != 0;
}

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

static wchar_t *utf8_to_wide(const char *text, int length) {
    wchar_t *wide;
    int count;
    if (length < 0) return NULL;
    if (length == 0) {
        wide = (wchar_t *)calloc(1, sizeof(wchar_t));
        return wide;
    }
    count = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
        text, length, NULL, 0);
    if (count <= 0) return NULL;
    wide = (wchar_t *)malloc(((size_t)count + 1) * sizeof(wchar_t));
    if (wide == NULL) return NULL;
    if (MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
            text, length, wide, count) != count) {
        free(wide);
        return NULL;
    }
    wide[count] = L'\0';
    return wide;
}

static wchar_t *desc_to_wide(const void *desc) {
    return utf8_to_wide(desc_data(desc), desc_len(desc));
}

static void enqueue_event(int type, palw_window *window,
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

static void purge_events_for_window(palw_window *window) {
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

static void bitmap_info(BITMAPINFO *info, int width, int height) {
    ZeroMemory(info, sizeof(*info));
    info->bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info->bmiHeader.biWidth = width;
    info->bmiHeader.biHeight = -height;
    info->bmiHeader.biPlanes = 1;
    info->bmiHeader.biBitCount = 32;
    info->bmiHeader.biCompression = BI_RGB;
}

static void blit_pixels(palw_window *window, HDC hdc) {
    BITMAPINFO info;
    if (window->pixels == NULL || window->pixel_width <= 0 ||
            window->pixel_height <= 0) {
        RECT rect;
        GetClientRect(window->hwnd, &rect);
        FillRect(hdc, &rect, (HBRUSH)(COLOR_WINDOW + 1));
        return;
    }
    bitmap_info(&info, window->pixel_width, window->pixel_height);
    StretchDIBits(hdc, 0, 0, window->width, window->height,
        0, 0, window->pixel_width, window->pixel_height,
        window->pixels, &info, DIB_RGB_COLORS, SRCCOPY);
}

static LRESULT CALLBACK window_proc(HWND hwnd, UINT message,
    WPARAM wparam, LPARAM lparam) {
    palw_window *window = (palw_window *)GetWindowLongPtrW(hwnd, GWLP_USERDATA);
    switch (message) {
    case WM_NCCREATE: {
        CREATESTRUCTW *create = (CREATESTRUCTW *)lparam;
        window = (palw_window *)create->lpCreateParams;
        window->hwnd = hwnd;
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, (LONG_PTR)window);
        return DefWindowProcW(hwnd, message, wparam, lparam);
    }
    case WM_PAINT: {
        PAINTSTRUCT paint;
        HDC hdc = BeginPaint(hwnd, &paint);
        if (window != NULL) {
            blit_pixels(window, hdc);
            EndPaint(hwnd, &paint);
            enqueue_event(PAL_EVENT_PAINT, window, 0, 0, 0, 0);
        } else {
            EndPaint(hwnd, &paint);
        }
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_SIZE:
        if (window != NULL) {
            window->width = (int)LOWORD(lparam);
            window->height = (int)HIWORD(lparam);
            enqueue_event(PAL_EVENT_RESIZE, window,
                window->width, window->height, 0, 0);
        }
        return 0;
    case WM_KEYDOWN:
    case WM_KEYUP:
        if (window != NULL)
            enqueue_event(PAL_EVENT_KEY, window,
                message == WM_KEYDOWN, 0, (int)wparam, 0);
        return 0;
    case WM_CHAR:
        /* x == 2 marks translated character input; key is the character code. */
        if (window != NULL)
            enqueue_event(PAL_EVENT_KEY, window, 2, 0, (int)wparam, 0);
        return 0;
    case WM_MOUSEMOVE:
        /* Deliver only left-button drag motion so hover does not flood. */
        if (window != NULL && (wparam & MK_LBUTTON)) {
            enqueue_event(PAL_EVENT_MOUSE, window,
                GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam), 1, 1);
        }
        return 0;
    case WM_LBUTTONDOWN:
    case WM_LBUTTONUP:
    case WM_RBUTTONDOWN:
    case WM_RBUTTONUP:
    case WM_MBUTTONDOWN:
    case WM_MBUTTONUP:
        if (window != NULL) {
            int button = 0;
            if (message == WM_LBUTTONDOWN || message == WM_LBUTTONUP) button = 1;
            if (message == WM_RBUTTONDOWN || message == WM_RBUTTONUP) button = 2;
            if (message == WM_MBUTTONDOWN || message == WM_MBUTTONUP) button = 3;
            if (message == WM_LBUTTONDOWN) SetCapture(hwnd);
            if (message == WM_LBUTTONUP && GetCapture() == hwnd)
                ReleaseCapture();
            enqueue_event(PAL_EVENT_MOUSE, window,
                GET_X_LPARAM(lparam), GET_Y_LPARAM(lparam),
                message == WM_LBUTTONDOWN || message == WM_RBUTTONDOWN ||
                    message == WM_MBUTTONDOWN,
                button);
        }
        return 0;
    case WM_CLOSE:
        if (window != NULL)
            enqueue_event(PAL_EVENT_CLOSE, window, 0, 0, 0, 0);
        return 0;
    case WM_NCDESTROY:
        SetWindowLongPtrW(hwnd, GWLP_USERDATA, 0);
        break;
    default:
        break;
    }
    return DefWindowProcW(hwnd, message, wparam, lparam);
}

int palw_init(void) {
    WNDCLASSEXW window_class;
    if (g_window_class != 0) return 0;
    g_instance = GetModuleHandleW(NULL);
    if (g_instance == NULL) return -1;
    g_gui_thread = GetCurrentThreadId();
    g_quit_message = RegisterWindowMessageW(L"UtPalQuitMessage");
    if (g_quit_message == 0) return -1;
    ZeroMemory(&window_class, sizeof(window_class));
    window_class.cbSize = sizeof(window_class);
    window_class.lpfnWndProc = window_proc;
    window_class.hInstance = g_instance;
    window_class.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_ARROW);
    window_class.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    window_class.lpszClassName = L"UtPalWindow";
    g_window_class = RegisterClassExW(&window_class);
    return g_window_class == 0 ? -1 : 0;
}

void *palw_create_window(const void *title_desc, int width, int height, int flags) {
    palw_window *window;
    wchar_t *title;
    RECT rect = {0, 0, width, height};
    DWORD style = WS_OVERLAPPEDWINDOW;
    (void)flags;
    if (palw_init() != 0 || width <= 0 || height <= 0) return NULL;
    window = (palw_window *)calloc(1, sizeof(palw_window));
    if (window == NULL) return NULL;
    window->width = width;
    window->height = height;
    window->title = desc_to_c(title_desc);
    title = desc_to_wide(title_desc);
    if (window->title == NULL || title == NULL) {
        free(window->title);
        free(title);
        free(window);
        return NULL;
    }
    AdjustWindowRectEx(&rect, style, FALSE, 0);
    if (CreateWindowExW(0, L"UtPalWindow", title, style,
            CW_USEDEFAULT, CW_USEDEFAULT,
            rect.right - rect.left, rect.bottom - rect.top,
            NULL, NULL, g_instance, window) == NULL) {
        free(window->title);
        free(title);
        free(window);
        return NULL;
    }
    free(title);
    return window;
}

void palw_show_window(void *ptr) {
    palw_window *window = (palw_window *)ptr;
    if (window == NULL || window->hwnd == NULL) return;
    ShowWindow(window->hwnd, SW_SHOW);
    SetForegroundWindow(window->hwnd);
    UpdateWindow(window->hwnd);
    enqueue_event(PAL_EVENT_PAINT, window, 0, 0, 0, 0);
}

void palw_hide_window(void *ptr) {
    palw_window *window = (palw_window *)ptr;
    if (window == NULL || window->hwnd == NULL) return;
    ShowWindow(window->hwnd, SW_HIDE);
}

void palw_set_title(void *ptr, const void *title_desc) {
    palw_window *window = (palw_window *)ptr;
    wchar_t *title;
    char *copy;
    if (window == NULL || window->hwnd == NULL) return;
    title = desc_to_wide(title_desc);
    copy = desc_to_c(title_desc);
    if (title == NULL || copy == NULL) {
        free(title);
        free(copy);
        return;
    }
    if (SetWindowTextW(window->hwnd, title)) {
        free(window->title);
        window->title = copy;
        copy = NULL;
    }
    free(copy);
    free(title);
}

void palw_present(void *pixels, int width, int height, int stride, void *ptr) {
    palw_window *window = (palw_window *)ptr;
    unsigned char *copy;
    size_t row_bytes;
    size_t size;
    int row;
    HDC hdc;
    if (window == NULL || window->hwnd == NULL || pixels == NULL ||
            width <= 0 || height <= 0) return;
    row_bytes = (size_t)width * 4;
    if (stride < 0 || (size_t)stride < row_bytes ||
            (size_t)height > SIZE_MAX / row_bytes) return;
    size = row_bytes * (size_t)height;
    copy = (unsigned char *)malloc(size);
    if (copy == NULL) return;
    for (row = 0; row < height; ++row)
        memcpy(copy + (size_t)row * row_bytes,
            (const unsigned char *)pixels + (size_t)row * (size_t)stride,
            row_bytes);
    free(window->pixels);
    window->pixels = copy;
    window->pixel_width = width;
    window->pixel_height = height;
    window->pixel_stride = (int)row_bytes;
    hdc = GetDC(window->hwnd);
    if (hdc != NULL) {
        blit_pixels(window, hdc);
        ReleaseDC(window->hwnd, hdc);
    }
}

int palw_poll_event(void *event_ptr) {
    MSG message;
    if (quit_requested() && !g_quit_reported) {
        g_quit_reported = 1;
        enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
    if (dequeue_event(event_ptr)) return 1;
    while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
        if (message.message == WM_QUIT ||
                (g_quit_message != 0 && message.message == g_quit_message)) {
            InterlockedExchange(&g_quit, 1);
            continue;
        }
        TranslateMessage(&message);
        DispatchMessageW(&message);
        if (dequeue_event(event_ptr)) return 1;
    }
    if (quit_requested() && !g_quit_reported) {
        g_quit_reported = 1;
        enqueue_event(PAL_EVENT_QUIT, NULL, 0, 0, 0, 0);
    }
    return dequeue_event(event_ptr);
}

int palw_wait_event(void *event_ptr, int timeout) {
    ULONGLONG deadline;
    if (palw_poll_event(event_ptr)) return 1;
    if (timeout <= 0 || quit_requested()) return 0;
    deadline = GetTickCount64() + (ULONGLONG)timeout;
    for (;;) {
        ULONGLONG now = GetTickCount64();
        DWORD remaining;
        DWORD rc;
        if (now >= deadline) return dequeue_event(event_ptr);
        remaining = (DWORD)(deadline - now);
        rc = MsgWaitForMultipleObjects(0, NULL, FALSE, remaining, QS_ALLINPUT);
        if (rc == WAIT_OBJECT_0) {
            if (palw_poll_event(event_ptr)) return 1;
            if (quit_requested()) return 0;
            continue;
        }
        return dequeue_event(event_ptr);
    }
}

long long palw_now_ms(void) {
    return (long long)GetTickCount64();
}

void palw_inject_event(int type, void *window, int x, int y,
        int key, int button) {
    enqueue_event(type, (palw_window *)window, x, y, key, button);
}

void palw_quit(void) {
    InterlockedExchange(&g_quit, 1);
    if (g_gui_thread == 0) return;
    if (GetCurrentThreadId() == g_gui_thread) {
        PostQuitMessage(0);
    } else {
        PostThreadMessageW(g_gui_thread, g_quit_message, 0, 0);
    }
}

void palw_destroy_window(void *ptr) {
    palw_window *window = (palw_window *)ptr;
    if (window == NULL) return;
    window->destroying = 1;
    purge_events_for_window(window);
    if (window->hwnd != NULL) DestroyWindow(window->hwnd);
    free(window->pixels);
    free(window->title);
    free(window);
}

static uint32_t win_rgb_from_colorref(COLORREF c) {
    return ((uint32_t)(c & 0xFFu) << 16) | (uint32_t)(c & 0xFF00u) |
        ((uint32_t)((c >> 16) & 0xFFu));
}

static uint32_t win_mix_rgb(uint32_t fg, uint32_t bg,
        unsigned int num, unsigned int den) {
    unsigned int ar = (fg >> 16) & 0xFFu, ag = (fg >> 8) & 0xFFu, ab = fg & 0xFFu;
    unsigned int br = (bg >> 16) & 0xFFu, bg_g = (bg >> 8) & 0xFFu, bb = bg & 0xFFu;
    unsigned int r = (ar * num + br * (den - num)) / den;
    unsigned int g = (ag * num + bg_g * (den - num)) / den;
    unsigned int b = (ab * num + bb * (den - num)) / den;
    return (r << 16) | (g << 8) | b;
}

int palw_theme_color(int role) {
    uint32_t shadow, btnface, accent, input_bg;
    switch (role) {
        case 0:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_3DFACE));
        case 1:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_BTNFACE));
        case 2:
            shadow = win_rgb_from_colorref(GetSysColor(COLOR_BTNSHADOW));
            btnface = win_rgb_from_colorref(GetSysColor(COLOR_BTNFACE));
            return (int)win_mix_rgb(shadow, btnface, 2u, 3u);
        case 3:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_WINDOW));
        case 4:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_WINDOWTEXT));
        case 5:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_HIGHLIGHT));
        case 6:
            accent = win_rgb_from_colorref(GetSysColor(COLOR_HIGHLIGHT));
            input_bg = win_rgb_from_colorref(GetSysColor(COLOR_WINDOW));
            return (int)win_mix_rgb(accent, input_bg, 1u, 5u);
        case 7:
            shadow = win_rgb_from_colorref(GetSysColor(COLOR_BTNSHADOW));
            input_bg = win_rgb_from_colorref(GetSysColor(COLOR_WINDOW));
            return (int)win_mix_rgb(shadow, input_bg, 1u, 2u);
        case 8:
            return (int)win_rgb_from_colorref(GetSysColor(COLOR_GRAYTEXT));
        default:
            return 0;
    }
}

int palw_theme_metric(int metric) {
    uint32_t win_bg;
    unsigned int lum;
    switch (metric) {
        case 1:
            return 1; /* Windows style family */
        case 2:
            return 4; /* corner radius in pixels */
        case 3:
            win_bg = (uint32_t)palw_theme_color(0);
            lum = ((win_bg >> 16) & 0xFFu) * 299u +
                ((win_bg >> 8) & 0xFFu) * 587u + (win_bg & 0xFFu) * 114u;
            return (lum < 128000u) ? 1 : 0;
        default:
            return 0;
    }
}

int palw_text_measure(const void *text_desc, int size) {
    wchar_t *text = desc_to_wide(text_desc);
    HDC hdc;
    HFONT font;
    HFONT old_font;
    SIZE extent = {0, 0};
    int result;
    if (text == NULL) return 0;
    if (size <= 0) size = 16;
    hdc = GetDC(NULL);
    if (hdc == NULL) {
        free(text);
        return desc_len(text_desc) * 8;
    }
    font = CreateFontW(-size, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
        CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    if (font == NULL) {
        ReleaseDC(NULL, hdc);
        free(text);
        return desc_len(text_desc) * 8;
    }
    old_font = (HFONT)SelectObject(hdc, font);
    GetTextExtentPoint32W(hdc, text, (int)wcslen(text), &extent);
    SelectObject(hdc, old_font);
    DeleteObject(font);
    ReleaseDC(NULL, hdc);
    free(text);
    result = (int)extent.cx;
    return result > 0 ? result : desc_len(text_desc) * 8;
}

void palw_text_draw(void *pixels, int width, int height, int stride,
    const void *text_desc, int x, int y) {
    wchar_t *text;
    BITMAPINFO info;
    HDC hdc;
    HBITMAP bitmap;
    HGDIOBJ old_bitmap;
    HFONT font;
    HGDIOBJ old_font;
    void *bits = NULL;
    int row;
    uint32_t tc;
    if (pixels == NULL || width <= 0 || height <= 0 ||
            stride < width * 4 || desc_len(text_desc) <= 0) return;
    text = desc_to_wide(text_desc);
    if (text == NULL) return;
    bitmap_info(&info, width, height);
    hdc = CreateCompatibleDC(NULL);
    if (hdc == NULL) {
        free(text);
        return;
    }
    bitmap = CreateDIBSection(hdc, &info, DIB_RGB_COLORS, &bits, NULL, 0);
    if (bitmap == NULL || bits == NULL) {
        if (bitmap != NULL) DeleteObject(bitmap);
        DeleteDC(hdc);
        free(text);
        return;
    }
    for (row = 0; row < height; ++row)
        memcpy((unsigned char *)bits + (size_t)row * width * 4,
            (const unsigned char *)pixels + (size_t)row * stride,
            (size_t)width * 4);
    old_bitmap = SelectObject(hdc, bitmap);
    font = CreateFontW(-16, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
        CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_DONTCARE, L"Segoe UI");
    if (font != NULL) {
        old_font = SelectObject(hdc, font);
        SetBkMode(hdc, TRANSPARENT);
        tc = (uint32_t)palw_theme_color(4);
        SetTextColor(hdc, RGB((int)((tc >> 16) & 0xFFu),
            (int)((tc >> 8) & 0xFFu), (int)(tc & 0xFFu)));
        TextOutW(hdc, x, y, text, (int)wcslen(text));
        SelectObject(hdc, old_font);
        DeleteObject(font);
    }
    GdiFlush();
    for (row = 0; row < height; ++row)
        memcpy((unsigned char *)pixels + (size_t)row * stride,
            (const unsigned char *)bits + (size_t)row * width * 4,
            (size_t)width * 4);
    SelectObject(hdc, old_bitmap);
    DeleteObject(bitmap);
    DeleteDC(hdc);
    free(text);
}
