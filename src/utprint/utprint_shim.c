#include <stdlib.h>

void upr_set_page_size(void *printer, int width, int height) {
    (void)printer;
    (void)width;
    (void)height;
}

void upr_page_size(void *printer, int width, int height) {
    (void)printer;
    (void)width;
    (void)height;
}

void upr_set_resolution(void *printer, int dpi) {
    (void)printer;
    (void)dpi;
}

int upr_resolution(void *printer) {
    (void)printer;
    return 0;
}

int upr_print(void *printer) {
    (void)printer;
    return 0;
}

void upr_abort(void *printer) {
    (void)printer;
}
