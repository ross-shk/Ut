/* utcore/ucore_shim.c — host process command-line argument access for utcore.
   Owner: utcore. Spec: specs/utcore.json (UApplication_Argument_*). */
#include <stdio.h>
#include <string.h>

#ifdef _WIN32
extern char ***__p___argv(void);

static int ut_arg_count_raw(void) {
    char **argv = *__p___argv();
    int n = 0;
    if (!argv) return 0;
    while (n < 32768 && argv[n]) n++;
    return n;
}

static const char *ut_arg_raw(int index) {
    char **argv = *__p___argv();
    if (!argv || index < 0 || index >= ut_arg_count_raw()) return NULL;
    return argv[index];
}
#elif defined(__APPLE__)
#include <crt_externs.h>

static int ut_arg_count_raw(void) {
    return *_NSGetArgc();
}

static const char *ut_arg_raw(int index) {
    char **argv = *_NSGetArgv();
    int argc = *_NSGetArgc();
    if (!argv || index < 0 || index >= argc) return NULL;
    return argv[index];
}
#else
#define UT_ARGS_CAP 65536
static char ut_cmdline[UT_ARGS_CAP];
static int ut_offsets[UT_ARGS_CAP / 2];
static int ut_argc_cached = -1;

static void ut_load_cmdline(void) {
    FILE *f;
    size_t n = 0;
    int count = 0;
    if (ut_argc_cached >= 0) return;
    f = fopen("/proc/self/cmdline", "rb");
    if (!f) {
        ut_argc_cached = 0;
        return;
    }
    n = fread(ut_cmdline, 1, sizeof(ut_cmdline), f);
    fclose(f);
    ut_cmdline[0] = '\0';
    {
        size_t i = 0;
        while (i < n && count < (int)(UT_ARGS_CAP / 2)) {
            size_t start = i;
            while (i < n && ut_cmdline[i] != '\0') i++;
            ut_cmdline[i] = '\0';
            ut_offsets[count++] = (int)start;
            i++;
        }
    }
    ut_argc_cached = count;
}

static int ut_arg_count_raw(void) {
    ut_load_cmdline();
    return ut_argc_cached;
}

static const char *ut_arg_raw(int index) {
    ut_load_cmdline();
    if (index < 0 || index >= ut_argc_cached) return NULL;
    return ut_cmdline + ut_offsets[index];
}
#endif

int ucore_arg_count(void) {
    return ut_arg_count_raw();
}

int ucore_arg_copy(int index, char *buf, int cap) {
    const char *src;
    size_t len;
    if (!buf || cap <= 0) return -1;
    buf[0] = '\0';
    if (index < 0 || index >= ut_arg_count_raw()) return -1;
    src = ut_arg_raw(index);
    if (!src) return -1;
    len = strlen(src);
    if ((int)len >= cap) len = (size_t)(cap - 1);
    memcpy(buf, src, len);
    buf[len] = '\0';
    return (int)len;
}
