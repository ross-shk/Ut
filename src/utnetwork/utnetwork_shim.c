#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#else
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <pthread.h>
#include <sys/ioctl.h>
#include <sys/time.h>
#include <sys/socket.h>
#include <netdb.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#endif

static int desc_len(const void *desc) { return *(const int *)desc; }
static const char *desc_data(const void *desc) { return (const char *)desc + 4; }

static char *desc_to_cstr(const void *desc) {
    int len = desc_len(desc);
    char *buf = (char *)malloc(len + 1);
    memcpy(buf, desc_data(desc), len);
    buf[len] = 0;
    return buf;
}

#ifdef _WIN32
static int wsa_ready = 0;
static void ensure_wsa(void) {
    if (!wsa_ready) {
        WSADATA w;
        WSAStartup(MAKEWORD(2,2), &w);
        wsa_ready = 1;
    }
}
#endif

int utnet_connect(const void *host_desc, int port) {
#ifdef _WIN32
    ensure_wsa();
#endif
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
#ifdef _WIN32
        SOCKET s = socket(rp->ai_family, rp->ai_socktype, rp->ai_protocol);
        if (s == INVALID_SOCKET) continue;
        if (connect(s, rp->ai_addr, (int)rp->ai_addrlen) == 0) { fd = (int)s; break; }
        closesocket(s);
#else
        int s = socket(rp->ai_family, rp->ai_socktype, rp->ai_protocol);
        if (s < 0) continue;
        if (connect(s, rp->ai_addr, rp->ai_addrlen) == 0) { fd = s; break; }
        close(s);
#endif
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
#ifdef _WIN32
        int n = (int)send((SOCKET)fd, buf + total, len - total, 0);
#else
        int n = (int)send(fd, buf + total, len - total, 0);
#endif
        if (n <= 0) { free(buf); return total; }
        total += n;
    }
    free(buf);
    return total;
}

void *utnet_read(int fd, int max) {
    if (max < 1) max = 1;
    char *buf = (char *)malloc(max + 1);
#ifdef _WIN32
    int n = (int)recv((SOCKET)fd, buf, max, 0);
#else
    int n = (int)recv(fd, buf, max, 0);
#endif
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
#ifdef _WIN32
        int n = (int)recv((SOCKET)fd, buf + len, 1024, 0);
#else
        int n = (int)recv(fd, buf + len, 1024, 0);
#endif
        if (n <= 0) break;
        len += n;
    }
    buf[len] = 0;
    return buf;
}

void utnet_close(int fd) {
    if (fd >= 0) {
#ifdef _WIN32
        closesocket((SOCKET)fd);
#else
        close(fd);
#endif
    }
}

void utnet_free(void *p) { free(p); }


/* ---------- Task 10 exact-length socket operations ---------- */

#ifdef _WIN32
#define UT_FD(x) ((SOCKET)(x))
#else
#define UT_FD(x) (x)
#endif

static void set_nonblock_fd(int fd) {
#ifdef _WIN32
    u_long mode = 1;
    ioctlsocket(UT_FD(fd), FIONBIO, &mode);
#else
    fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);
#endif
}


int utnet_write_data(int fd, const void *data, int length) {
    if (fd < 0 || length < 0 || (!data && length > 0)) return -1;
    if (length == 0) return 0;
    const char *p = (const char *)data;
    int total = 0;
    while (total < length) {
        int flags = 0;
#ifdef MSG_NOSIGNAL
        flags = MSG_NOSIGNAL;
#endif
#ifdef _WIN32
        int n = (int)send(UT_FD(fd), p + total, length - total, flags);
#else
        int n = (int)send(fd, p + total, length - total, flags);
#endif
        if (n < 0) {
#ifndef _WIN32
            if (errno == EINTR) continue;
#endif
            return -1;
        }
        if (n == 0) return -1;
        total += n;
    }
    return total;
}

static int ut_net_last_native_err = 0;
int utnet_test_last_native_err(void) { return ut_net_last_native_err; }

int utnet_read_into(int fd, void *buffer, int capacity) {
    if (fd < 0 || capacity < 0 || (!buffer && capacity > 0)) return -1;
    if (capacity == 0) return 0;
    for (;;) {
#ifdef _WIN32
        int n = (int)recv(UT_FD(fd), (char *)buffer, capacity, 0);
#else
        int n = (int)recv(fd, buffer, capacity, 0);
#endif
        if (n < 0) {
#ifdef _WIN32
            ut_net_last_native_err = (int)WSAGetLastError();
            if (ut_net_last_native_err == WSAEINTR) continue;
#else
            ut_net_last_native_err = (int)errno;
            if (errno == EINTR) continue;
#endif
            return -1;
        }
        ut_net_last_native_err = 0;
        return n;
    }
}

int utnet_bytes_available(int fd, int *available) {
    if (fd < 0 || !available) return -1;
#ifdef _WIN32
    u_long n = 0;
    if (ioctlsocket(UT_FD(fd), FIONREAD, &n) != 0) return -1;
#else
    unsigned long n = 0;
    if (ioctl(fd, FIONREAD, &n) != 0) return -1;
#endif
    *available = (int)n;
    return 0;
}

int utnet_socket_connected(int fd) {
    if (fd < 0) return 0;
    struct sockaddr_storage ss;
#ifdef _WIN32
    int slen = (int)sizeof(ss);
#else
    socklen_t slen = (socklen_t)sizeof(ss);
#endif
    if (getpeername(UT_FD(fd), (struct sockaddr *)&ss, &slen) != 0) return 0;
    /* getpeername alone still succeeds after a peer FIN on Windows; probe
       with zero-timeout select + MSG_PEEK without consuming data. */
    fd_set rfds;
    FD_ZERO(&rfds);
    FD_SET(UT_FD(fd), &rfds);
    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 0;
    int sr = select(fd + 1, &rfds, NULL, NULL, &tv);
    if (sr < 0) return 0;
    if (sr == 0) return 1;
    char probe = 0;
    int n = (int)recv(UT_FD(fd), &probe, 1, MSG_PEEK);
    if (n == 0) return 0;
    if (n < 0) {
#ifdef _WIN32
        int e = WSAGetLastError();
        if (e == WSAEWOULDBLOCK) return 1;
#else
        if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) return 1;
#endif
        return 0;
    }
    return 1;
}

static int utnet_sock_port(int fd, int peer) {
    if (fd < 0) return -1;
    struct sockaddr_storage ss;
#ifdef _WIN32
    int slen = (int)sizeof(ss);
#else
    socklen_t slen = (socklen_t)sizeof(ss);
#endif
    int rc = peer ? getpeername(UT_FD(fd), (struct sockaddr *)&ss, &slen)
                  : getsockname(UT_FD(fd), (struct sockaddr *)&ss, &slen);
    if (rc != 0) return -1;
    if (ss.ss_family == AF_INET)
        return (int)ntohs(((struct sockaddr_in *)&ss)->sin_port);
    if (ss.ss_family == AF_INET6)
        return (int)ntohs(((struct sockaddr_in6 *)&ss)->sin6_port);
    return -1;
}

int utnet_local_port(int fd) { return utnet_sock_port(fd, 0); }
int utnet_peer_port(int fd) { return utnet_sock_port(fd, 1); }

int utnet_peer_address(int fd, char *buf, int cap) {
    if (!buf || cap <= 0) return -1;
    buf[0] = 0;
    if (fd < 0) return -1;
    struct sockaddr_storage ss;
#ifdef _WIN32
    int slen = (int)sizeof(ss);
#else
    socklen_t slen = (socklen_t)sizeof(ss);
#endif
    if (getpeername(UT_FD(fd), (struct sockaddr *)&ss, &slen) != 0) return -1;
    if (getnameinfo((struct sockaddr *)&ss, slen, buf, (socklen_t)cap,
                    NULL, 0, NI_NUMERICHOST) != 0) return -1;
    size_t n = strlen(buf);
    if (n >= (size_t)cap) n = (size_t)cap - 1;
    return (int)n;
}

/* ---------- Loopback fixtures for headless network tests ---------- */

static void ut_test_set_blocking(int fd) {
#ifdef _WIN32
    u_long mode = 0;
    ioctlsocket(UT_FD(fd), FIONBIO, &mode);
#else
    fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) & ~O_NONBLOCK);
#endif
}

typedef struct {
    int listen_fd;
    volatile int stop_flag;
    int port;
    volatile long bytes_in;
    volatile long conns;
    volatile long last_in_rc;
    volatile long loops;
    int mode;          /* 0 = echo, 1 = close once, 2 = scripted HTTP */
    int reset_flag;
    char *payload;
    int payload_len;
    int delay_ms;
#ifdef _WIN32
    HANDLE thread;
#else
    pthread_t thread;
#endif
} ut_test_srv;

static long long ut_test_now_ms(void) {
#ifdef _WIN32
    return (long long)GetTickCount64();
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000LL + ts.tv_nsec / 1000000LL;
#endif
}

void utnet_test_sleep_ms(int ms) {
    if (ms <= 0) return;
#ifdef _WIN32
    Sleep((DWORD)ms);
#else
    struct timespec ts;
    ts.tv_sec = ms / 1000;
    ts.tv_nsec = (long)(ms % 1000) * 1000000L;
    nanosleep(&ts, NULL);
#endif
}

static void ut_test_set_recv_timeout(int fd, int ms) {
#ifdef _WIN32
    DWORD tv = (DWORD)ms;
    setsockopt(UT_FD(fd), SOL_SOCKET, SO_RCVTIMEO,
               (const char *)&tv, (int)sizeof(tv));
#else
    struct timeval tv;
    tv.tv_sec = ms / 1000;
    tv.tv_usec = (ms % 1000) * 1000;
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, (socklen_t)sizeof(tv));
#endif
}

static void ut_test_close_client(int c) {
#ifdef _WIN32
    closesocket(UT_FD(c));
#else
    close(c);
#endif
}

static void ut_test_run(ut_test_srv *srv) {
    long long deadline = ut_test_now_ms() + 15000LL;
    for (;;) {
        if (srv->stop_flag) return;
        if (srv->mode != 0 && ut_test_now_ms() > deadline) return;
        struct sockaddr_storage ss;
#ifdef _WIN32
        int slen = (int)sizeof(ss);
        SOCKET raw = accept((SOCKET)srv->listen_fd,
                            (struct sockaddr *)&ss, &slen);
        int c = (raw == INVALID_SOCKET) ? -1 : (int)raw;
#else
        socklen_t slen = (socklen_t)sizeof(ss);
        int c = accept(srv->listen_fd, (struct sockaddr *)&ss, &slen);
#endif
        if (c < 0) {
            utnet_test_sleep_ms(5);
            continue;
        }
        ut_test_set_blocking(c);
        srv->conns = srv->conns + 1;
        if (srv->mode == 0) {
            ut_test_set_recv_timeout(c, 5000);
            for (;;) {
                if (srv->stop_flag) break;
                char tmp[4096];
                int n;
#ifdef _WIN32
                n = (int)recv(UT_FD(c), tmp, (int)sizeof(tmp), 0);
#else
                n = (int)recv(c, tmp, (int)sizeof(tmp), 0);
#endif
                if (n <= 0) {
#ifdef _WIN32
                    srv->last_in_rc = (long)WSAGetLastError();
#else
                    srv->last_in_rc = (long)errno;
#endif
                    break;
                }
                srv->loops = srv->loops + 1;
                srv->bytes_in = srv->bytes_in + (long)n;
                if (utnet_write_data(c, tmp, n) != n) break;
            }
            ut_test_close_client(c);
        } else if (srv->mode == 2) {
            ut_test_set_recv_timeout(c, 5000);
            char rq[16384];
            int rn = 0;
            int req_done = 0;
            while (rn < (int)sizeof(rq) && !srv->stop_flag) {
                int n;
#ifdef _WIN32
                n = (int)recv(UT_FD(c), rq + rn, (int)sizeof(rq) - rn, 0);
#else
                n = (int)recv(c, rq + rn, (int)sizeof(rq) - rn, 0);
#endif
                if (n <= 0) break;
                int from = rn - 3;
                if (from < 0) from = 0;
                rn += n;
                for (int k = from; k + 3 < rn; k++) {
                    if (rq[k] == '\r' && rq[k+1] == '\n' &&
                        rq[k+2] == '\r' && rq[k+3] == '\n') {
                        req_done = 1;
                        break;
                    }
                }
                if (req_done) break;
            }
            if (srv->delay_ms > 0) {
                long long d = ut_test_now_ms() + srv->delay_ms;
                while (ut_test_now_ms() < d && !srv->stop_flag)
                    utnet_test_sleep_ms(10);
            }
            if (!srv->stop_flag && srv->payload && srv->payload_len > 0) {
                int sent = 0;
                while (sent < srv->payload_len) {
                    int n;
#ifdef _WIN32
                    n = (int)send(UT_FD(c), srv->payload + sent,
                                  srv->payload_len - sent, 0);
#else
#ifdef MSG_NOSIGNAL
                    n = (int)send(c, srv->payload + sent,
                                  srv->payload_len - sent, MSG_NOSIGNAL);
#else
                    n = (int)send(c, srv->payload + sent,
                                  srv->payload_len - sent, 0);
#endif
#endif
                        if (n <= 0) break;
                    sent += n;
                }
            }
#ifdef _WIN32
            shutdown(UT_FD(c), SD_SEND);
#else
            shutdown(c, SHUT_WR);
#endif
            utnet_test_sleep_ms(15);
            ut_test_close_client(c);
            return;
        } else {
            if (srv->reset_flag) {
                struct linger lin;
                lin.l_onoff = 1;
                lin.l_linger = 0;
#ifdef _WIN32
                setsockopt(UT_FD(c), SOL_SOCKET, SO_LINGER,
                           (const char *)&lin, (int)sizeof(lin));
#else
                setsockopt(c, SOL_SOCKET, SO_LINGER,
                           &lin, (socklen_t)sizeof(lin));
#endif
            }
            ut_test_close_client(c);
            return;
        }
    }
}

#ifdef _WIN32
static DWORD WINAPI ut_test_win_thread(LPVOID arg) {
    ut_test_run((ut_test_srv *)arg);
    return 0;
}
#else
static void *ut_test_posix_thread(void *arg) {
    ut_test_run((ut_test_srv *)arg);
    return NULL;
}
#endif

static void *ut_test_server_start_ex(int mode, int reset_flag,
                                     const void *payload, int payload_len,
                                     int delay_ms) {
#ifdef _WIN32
    ensure_wsa();
#endif
    int fd = (int)socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return NULL;
    int one = 1;
    setsockopt(UT_FD(fd), SOL_SOCKET, SO_REUSEADDR,
               (const char *)&one, (int)sizeof(one));
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    if (bind(UT_FD(fd), (struct sockaddr *)&addr, (int)sizeof(addr)) != 0) {
        ut_test_close_client(fd);
        return NULL;
    }
#ifdef _WIN32
    int alen = (int)sizeof(addr);
#else
    socklen_t alen = (socklen_t)sizeof(addr);
#endif
    if (getsockname(UT_FD(fd), (struct sockaddr *)&addr, &alen) != 0) {
        ut_test_close_client(fd);
        return NULL;
    }
    if (listen(UT_FD(fd), 16) != 0) {
        ut_test_close_client(fd);
        return NULL;
    }
    set_nonblock_fd(fd);

    ut_test_srv *srv = (ut_test_srv *)calloc(1, sizeof(ut_test_srv));
    if (!srv) {
        ut_test_close_client(fd);
        return NULL;
    }
    srv->listen_fd = fd;
    srv->port = (int)ntohs(addr.sin_port);
    srv->mode = mode;
    srv->reset_flag = reset_flag;
    if (payload_len > 0 && payload) {
        srv->payload = (char *)malloc((size_t)payload_len);
        if (!srv->payload) {
            ut_test_close_client(fd);
            free(srv);
            return NULL;
        }
        memcpy(srv->payload, payload, (size_t)payload_len);
    }
    srv->payload_len = payload_len;
    srv->delay_ms = delay_ms;
#ifdef _WIN32
    srv->thread = CreateThread(NULL, 0, ut_test_win_thread, srv, 0, NULL);
    if (!srv->thread) {
        ut_test_close_client(fd);
        free(srv);
        return NULL;
    }
#else
    if (pthread_create(&srv->thread, NULL, ut_test_posix_thread, srv) != 0) {
        ut_test_close_client(fd);
        free(srv);
        return NULL;
    }
#endif
    return srv;
}

static void *ut_test_server_start(int mode, int reset_flag) {
    return ut_test_server_start_ex(mode, reset_flag, NULL, 0, 0);
}

void *utnet_test_echo_server_start(void) {
    return ut_test_server_start(0, 0);
}

void *utnet_test_close_server_start(int reset_flag) {
    return ut_test_server_start(1, reset_flag ? 1 : 0);
}

void utnet_test_server_join(void *handle) {
    if (!handle) return;
    ut_test_srv *srv = (ut_test_srv *)handle;
    srv->stop_flag = 1;
#ifdef _WIN32
    if (srv->thread) {
        WaitForSingleObject(srv->thread, 20000);
        CloseHandle(srv->thread);
    }
#else
    pthread_join(srv->thread, NULL);
#endif
    ut_test_close_client(srv->listen_fd);
    free(srv->payload);
    free(srv);
}

int utnet_test_server_port(void *handle) {
    if (!handle) return -1;
    return ((ut_test_srv *)handle)->port;
}

int utnet_test_server_stat(void *handle, int which) {
    if (!handle) return -1;
    ut_test_srv *srv = (ut_test_srv *)handle;
    if (which == 2) return (int)srv->last_in_rc;
    if (which == 3) return (int)srv->loops;
    return (int)(which == 0 ? srv->bytes_in : srv->conns);
}

void utnet_test_fill_pattern(void *buf, int n) {
    if (!buf || n <= 0) return;
    unsigned char *p = (unsigned char *)buf;
    for (int i = 0; i < n; i++) p[i] = (unsigned char)((i * 131 + 17) & 255);
}

int utnet_test_bytes_equal(const void *a, int ao, const void *b, int bo, int n) {
    if (n < 0 || !a || !b) return 0;
    if (n == 0) return 1;
    return memcmp((const char *)a + ao, (const char *)b + bo, (size_t)n) == 0
               ? 1 : 0;
}


/* ---- Task 11: deadline-aware HTTP/1.x GET into caller buffer ----
 * Error codes returned directly match utcore UErr_* constants:
 * -3 UErr_Invalid_Argument, -7 UErr_Network, -8 UErr_Buffer_Too_Small,
 * -9 UErr_Timeout, -10 UErr_Malformed_Response, -11 not produced here
 * (scheme filtering is done in PL/I before calling this function).
 */
#ifdef _WIN32
#define UT_HTTP_ERR() WSAGetLastError()
#define UT_HTTP_AGAIN(e) ((e) == WSAEWOULDBLOCK)
#define UT_HTTP_EINTR(e) ((e) == WSAEINTR)
#define UT_HTTP_INPROG(e) ((e) == WSAEINPROGRESS || \
                           (e) == WSAEWOULDBLOCK || (e) == WSAEINVAL)
#else
#define UT_HTTP_ERR() errno
#define UT_HTTP_AGAIN(e) ((e) == EAGAIN || (e) == EWOULDBLOCK)
#define UT_HTTP_EINTR(e) ((e) == EINTR)
#define UT_HTTP_INPROG(e) ((e) == EINPROGRESS)
#endif

static int ut_http_wait_fd(int fd, int for_write, long long deadline) {
    for (;;) {
        long long rem = deadline - ut_test_now_ms();
        if (rem <= 0) return -9;
        struct timeval tv;
        tv.tv_sec = (long)(rem / 1000LL);
        tv.tv_usec = (long)((rem % 1000LL) * 1000LL);
        fd_set rfds, wfds;
        FD_ZERO(&rfds);
        FD_ZERO(&wfds);
        if (for_write) FD_SET(UT_FD(fd), &wfds);
        else FD_SET(UT_FD(fd), &rfds);
        int rc = select(fd + 1, for_write ? NULL : &rfds,
                        for_write ? &wfds : NULL, NULL, &tv);
        if (rc > 0) return 1;
        if (rc == 0) continue;
        int e = UT_HTTP_ERR();
        if (UT_HTTP_EINTR(e)) continue;
        return -7;
    }
}

static int ut_http_connect(const char *host, int port, long long deadline,
                           int *timed_out) {
    *timed_out = 0;
    struct addrinfo hints, *res = NULL, *ai;
    char portstr[16];
    snprintf(portstr, sizeof(portstr), "%d", port);
    memset(&hints, 0, sizeof(hints));
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, portstr, &hints, &res) != 0) return -1;
    int connected = -1;
    for (ai = res; ai != NULL; ai = ai->ai_next) {
        if (ut_test_now_ms() >= deadline) {
            *timed_out = 1;
            break;
        }
        int sfd;
#ifdef _WIN32
        SOCKET raw = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
        sfd = (raw == INVALID_SOCKET) ? -1 : (int)raw;
#else
        sfd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);
#endif
        if (sfd < 0) continue;
        set_nonblock_fd(sfd);
        int rc = connect(UT_FD(sfd), ai->ai_addr, (int)ai->ai_addrlen);
        if (rc != 0) {
            int e = UT_HTTP_ERR();
            if (!UT_HTTP_INPROG(e) && !UT_HTTP_EINTR(e)) {
                ut_test_close_client(sfd);
                continue;
            }
            int w = 0;
            for (;;) {
                long long rem = deadline - ut_test_now_ms();
                if (rem <= 0) {
                    w = -9;
                    break;
                }
                struct timeval tv;
                tv.tv_sec = (long)(rem / 1000LL);
                tv.tv_usec = (long)((rem % 1000LL) * 1000LL);
                fd_set wfds, efds;
                FD_ZERO(&wfds);
                FD_ZERO(&efds);
                FD_SET(UT_FD(sfd), &wfds);
                FD_SET(UT_FD(sfd), &efds);
                int src = select(sfd + 1, NULL, &wfds, &efds, &tv);
                if (src > 0) {
                    w = 1;
                    break;
                }
                if (src == 0) {
                    w = -9;
                    break;
                }
                if (UT_HTTP_EINTR(UT_HTTP_ERR())) continue;
                w = -7;
                break;
            }
            if (w < 0) {
                if (w == -9) *timed_out = 1;
                ut_test_close_client(sfd);
                if (*timed_out) break;
                continue;
            }
            int soerr = 0;
#ifdef _WIN32
            int sl = (int)sizeof(soerr);
#else
            socklen_t sl = (socklen_t)sizeof(soerr);
#endif
            if (getsockopt(UT_FD(sfd), SOL_SOCKET, SO_ERROR,
                           (char *)&soerr, &sl) != 0 || soerr != 0) {
                ut_test_close_client(sfd);
                continue;
            }
        }
        connected = sfd;
        break;
    }
    freeaddrinfo(res);
    return connected;
}

static int ut_http_recv_once(int fd, unsigned char *dst, int maxn,
                             long long deadline, int *eof_flag) {
    *eof_flag = 0;
    for (;;) {
        int w = ut_http_wait_fd(fd, 0, deadline);
        if (w < 0) return w;
        int n;
#ifdef _WIN32
        n = (int)recv(UT_FD(fd), (char *)dst, maxn, 0);
#else
        n = (int)recv(fd, (char *)dst, (size_t)maxn, 0);
#endif
        if (n > 0) return n;
        if (n == 0) {
            *eof_flag = 1;
            return 0;
        }
        int e = UT_HTTP_ERR();
        if (UT_HTTP_AGAIN(e) || UT_HTTP_EINTR(e)) continue;
        return -7;
    }
}

static int ut_http_send_all(int fd, const char *data, int len,
                            long long deadline) {
    int off = 0;
    while (off < len) {
        int w = ut_http_wait_fd(fd, 1, deadline);
        if (w < 0) return w;
        int n;
#ifdef _WIN32
        n = (int)send(UT_FD(fd), data + off, len - off, 0);
#else
#ifdef MSG_NOSIGNAL
        n = (int)send(fd, data + off, len - off, MSG_NOSIGNAL);
#else
        n = (int)send(fd, data + off, len - off, 0);
#endif
#endif
        if (n > 0) {
            off += n;
            continue;
        }
        if (n < 0) {
            int e = UT_HTTP_ERR();
            if (UT_HTTP_AGAIN(e) || UT_HTTP_EINTR(e)) continue;
        }
        return -7;
    }
    return 0;
}

static int ut_ci_eq(const unsigned char *a, int alen, const char *lit) {
    int i = 0;
    while (lit[i]) {
        if (i >= alen) return 0;
        unsigned char c = a[i];
        unsigned char l = (unsigned char)lit[i];
        if (c >= 'A' && c <= 'Z') c = (unsigned char)(c + 32);
        if (c != l) return 0;
        i++;
    }
    return i == alen;
}

static int ut_find_crlf(const unsigned char *b, int start, int end) {
    for (int i = start; i + 1 < end; i++) {
        if (b[i] == '\r' && b[i + 1] == '\n') return i;
    }
    return -1;
}

int utnet_http_get_into(const char *host, int host_len, int port,
                        const char *path, int path_len, int timeout_ms,
                        void *buf, int cap, int *status_out) {
    char host_c[256], path_c[1024];
    if (status_out) *status_out = 0;
    if (!host || !path || host_len < 1 || host_len > 255 ||
        path_len < 1 || path_len > 1023 || cap < 0) return -3;
    if (port < 1 || port > 65535) return -3;
    memcpy(host_c, host, host_len);
    host_c[host_len] = 0;
    memcpy(path_c, path, path_len);
    path_c[path_len] = 0;

    int eff_timeout = timeout_ms > 0 ? timeout_ms : 5000;
    long long deadline = ut_test_now_ms() + (long long)eff_timeout;

    int timed_out = 0;
    int fd = ut_http_connect(host_c, port, deadline, &timed_out);
    if (fd < 0) return timed_out ? -9 : -7;

    int hlen_extra = port != 80 ? 32 : 0;
    int req_cap = host_len + path_len + hlen_extra + 128;
    char *req = (char *)malloc((size_t)req_cap);
    if (!req) {
        ut_test_close_client(fd);
        return -7;
    }
    int rn;
    if (port != 80)
        rn = snprintf(req, (size_t)req_cap,
                      "GET %s HTTP/1.1\r\nHost: %s:%d\r\n"
                      "Connection: close\r\n\r\n",
                      path_c, host_c, port);
    else
        rn = snprintf(req, (size_t)req_cap,
                      "GET %s HTTP/1.1\r\nHost: %s\r\n"
                      "Connection: close\r\n\r\n",
                      path_c, host_c);
    if (rn < 0 || rn >= req_cap) {
        free(req);
        ut_test_close_client(fd);
        return -3;
    }
    int src = ut_http_send_all(fd, req, rn, deadline);
    free(req);
    if (src < 0) {
        ut_test_close_client(fd);
        return src;
    }

    unsigned char hbuf[65536];
    int total = 0;
    int hdr_end = -1;
    while (hdr_end < 0) {
        if (total >= (int)sizeof(hbuf)) {
            ut_test_close_client(fd);
            return -10;
        }
        int chunk = (int)sizeof(hbuf) - total;
        if (chunk > 4096) chunk = 4096;
        int eof_flag = 0;
        int n = ut_http_recv_once(fd, hbuf + total, chunk, deadline, &eof_flag);
        if (n < 0) {
            ut_test_close_client(fd);
            return n;
        }
        if (eof_flag) {
            /* EOF before complete header block = malformed response. */
            ut_test_close_client(fd);
            return -10;
        }
        int from = total - 3;
        if (from < 0) from = 0;
        total += n;
        for (int k = from; k + 3 < total; k++) {
            if (hbuf[k] == '\r' && hbuf[k+1] == '\n' &&
                hbuf[k+2] == '\r' && hbuf[k+3] == '\n') {
                hdr_end = k;
                break;
            }
        }
    }

    int line_end = ut_find_crlf(hbuf, 0, hdr_end + 2);
    if (line_end < 12 || memcmp(hbuf, "HTTP/1.", 7) != 0 ||
        hbuf[7] < '0' || hbuf[7] > '9' || hbuf[8] != ' ' ||
        hbuf[9] < '0' || hbuf[9] > '9' ||
        hbuf[10] < '0' || hbuf[10] > '9' ||
        hbuf[11] < '0' || hbuf[11] > '9') {
        ut_test_close_client(fd);
        return -10;
    }
    int status = (hbuf[9] - '0') * 100 + (hbuf[10] - '0') * 10 + (hbuf[11] - '0');
    if (status_out) *status_out = status;

    long long content_len = 0;
    int has_cl = 0;
    int pos = line_end + 2;
    while (pos < hdr_end) {
        int eol = ut_find_crlf(hbuf, pos, hdr_end);
        if (eol < 0) eol = hdr_end;
        int colon = -1;
        for (int i = pos; i < eol; i++) {
            if (hbuf[i] == ':') {
                colon = i;
                break;
            }
        }
        if (colon > pos) {
            int vs = colon + 1;
            int ve = eol;
            while (vs < ve && (hbuf[vs] == ' ' || hbuf[vs] == '\t')) vs++;
            while (ve > vs && (hbuf[ve-1] == ' ' || hbuf[ve-1] == '\t')) ve--;
            if (ut_ci_eq(hbuf + pos, colon - pos, "transfer-encoding")) {
                ut_test_close_client(fd);
                return -10;
            }
            if (ut_ci_eq(hbuf + pos, colon - pos, "content-length")) {
                if (vs >= ve) {
                    ut_test_close_client(fd);
                    return -10;
                }
                long long v = 0;
                for (int i = vs; i < ve; i++) {
                    if (hbuf[i] < '0' || hbuf[i] > '9' ||
                        v > 1000000000LL) {
                        ut_test_close_client(fd);
                        return -10;
                    }
                    v = v * 10 + (hbuf[i] - '0');
                }
                if (has_cl && v != content_len) {
                    ut_test_close_client(fd);
                    return -10;
                }
                content_len = v;
                has_cl = 1;
            }
        }
        pos = eol + 2;
    }

    int body_start = hdr_end + 4;
    int already = total - body_start;
    if (already < 0) already = 0;

    if (has_cl) {
        if (content_len > 67108864LL || content_len > (long long)cap) {
            ut_test_close_client(fd);
            return -8;
        }
        int need = (int)content_len;
        char *bbuf = (char *)malloc(need > 0 ? (size_t)need : 1u);
        if (!bbuf) {
            ut_test_close_client(fd);
            return -7;
        }
        int have = already < need ? already : need;
        if (have > 0) memcpy(bbuf, hbuf + body_start, (size_t)have);
        while (have < need) {
            int eof_flag = 0;
            int want = need - have;
            if (want > 8192) want = 8192;
            unsigned char tmp[8192];
            int n = ut_http_recv_once(fd, tmp, want, deadline, &eof_flag);
            if (n < 0) {
                free(bbuf);
                ut_test_close_client(fd);
                return n;
            }
            if (eof_flag) {
                free(bbuf);
                ut_test_close_client(fd);
                return -7;
            }
            memcpy(bbuf + have, tmp, (size_t)n);
            have += n;
        }
        if (need > 0 && buf) memcpy(buf, bbuf, (size_t)need);
        free(bbuf);
        ut_test_close_client(fd);
        return need;
    }

    /* Close-delimited body: buffer up to cap + 1 bytes only. */
    size_t bcap = (size_t)cap + 1u;
    char *bbuf = (char *)malloc(bcap);
    if (!bbuf) {
        ut_test_close_client(fd);
        return -7;
    }
    int have = already < (int)bcap ? already : (int)bcap;
    if (have > 0) memcpy(bbuf, hbuf + body_start, (size_t)have);
    if (have > cap) {
        free(bbuf);
        ut_test_close_client(fd);
        return -8;
    }
    for (;;) {
        unsigned char tmp[4096];
        int eof_flag = 0;
        int n = ut_http_recv_once(fd, tmp, (int)sizeof(tmp), deadline, &eof_flag);
        if (n < 0) {
            free(bbuf);
            ut_test_close_client(fd);
            return n;
        }
        if (eof_flag) break;
        if (have + n > (int)bcap) {
            free(bbuf);
            ut_test_close_client(fd);
            return -8;
        }
        memcpy(bbuf + have, tmp, (size_t)n);
        have += n;
        if (have > cap) {
            free(bbuf);
            ut_test_close_client(fd);
            return -8;
        }
    }
    if (have > 0 && buf) memcpy(buf, bbuf, (size_t)have);
    free(bbuf);
    ut_test_close_client(fd);
    return have;
}

void *utnet_test_http_server_start(const void *resp, int resp_len,
                                   int delay_ms) {
    if (resp_len < 0 || (resp_len > 0 && !resp)) return NULL;
    return ut_test_server_start_ex(2, 0, resp, resp_len, delay_ms);
}

int utnet_test_clock_ms(void) {
    return (int)(ut_test_now_ms() % 2000000000LL);
}

