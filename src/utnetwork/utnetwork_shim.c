#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/socket.h>
#include <netdb.h>
#include <netinet/in.h>

static int desc_len(const void *desc) { return *(const int *)desc; }
static const char *desc_data(const void *desc) { return (const char *)desc + 4; }

static char *desc_to_cstr(const void *desc) {
    int len = desc_len(desc);
    char *buf = (char *)malloc(len + 1);
    memcpy(buf, desc_data(desc), len);
    buf[len] = 0;
    return buf;
}

int utnet_connect(const void *host_desc, int port) {
    char *host = desc_to_cstr(host_desc);
    char portstr[16];
    snprintf(portstr, sizeof(portstr), "%d", port);
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, portstr, &hints, &res) != 0) {
        free(host);
        return -1;
    }
    int fd = -1;
    struct addrinfo *rp;
    for (rp = res; rp; rp = rp->ai_next) {
        fd = socket(rp->ai_family, rp->ai_socktype, rp->ai_protocol);
        if (fd < 0) continue;
        if (connect(fd, rp->ai_addr, rp->ai_addrlen) == 0) break;
        close(fd);
        fd = -1;
    }
    freeaddrinfo(res);
    free(host);
    return fd;
}

int utnet_write(int fd, const void *data_desc) {
    char *buf = desc_to_cstr(data_desc);
    int len = desc_len(data_desc);
    int total = 0;
    while (total < len) {
        int n = (int)send(fd, buf + total, len - total, 0);
        if (n <= 0) { free(buf); return total; }
        total += n;
    }
    free(buf);
    return total;
}

void *utnet_read(int fd, int max) {
    if (max < 1) max = 1;
    char *buf = (char *)malloc(max + 1);
    int n = (int)recv(fd, buf, max, 0);
    if (n < 0) n = 0;
    buf[n] = 0;
    return buf;
}

void *utnet_read_all(int fd) {
    size_t cap = 4096, len = 0;
    char *buf = (char *)malloc(cap);
    if (!buf) return NULL;
    for (;;) {
        if (len + 1024 > cap) {
            cap *= 2;
            char *nb = (char *)realloc(buf, cap);
            if (!nb) { free(buf); return NULL; }
            buf = nb;
        }
        int n = (int)recv(fd, buf + len, 1024, 0);
        if (n <= 0) break;
        len += n;
    }
    buf[len] = 0;
    return buf;
}

void utnet_close(int fd) {
    if (fd >= 0) close(fd);
}

void utnet_free(void *p) { free(p); }
