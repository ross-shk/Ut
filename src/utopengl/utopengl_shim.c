#include <stdlib.h>

int ugl_make_current(void *widget) {
    (void)widget;
    return 1;
}

void ugl_swap_buffers(void *widget) {
    (void)widget;
}

int ugl_context_current(void *widget) {
    (void)widget;
    return 0;
}

void *ugl_get_proc_address(const void *name_desc) {
    (void)name_desc;
    return NULL;
}
