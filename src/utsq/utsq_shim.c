#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <sqlite3.h>

typedef struct { sqlite3 *db; } dbh_t;
typedef struct { sqlite3 *db; sqlite3_stmt *stmt; int ncols; } qry_t;

static int desc_len(const void *desc) { return *(const int *)desc; }
static const char *desc_data(const void *desc) { return (const char *)desc + 4; }

void *utsq_open(const void *desc) {
    int len = desc_len(desc);
    char *buf = (char *)malloc(len + 1);
    memcpy(buf, desc_data(desc), len);
    buf[len] = 0;
    sqlite3 *db = NULL;
    if (sqlite3_open(buf, &db) != SQLITE_OK) {
        sqlite3_close(db);
        free(buf);
        return NULL;
    }
    free(buf);
    dbh_t *h = (dbh_t *)malloc(sizeof(dbh_t));
    h->db = db;
    return h;
}

void utsq_close(void *p) {
    if (!p) return;
    dbh_t *h = (dbh_t *)p;
    if (h->db) sqlite3_close(h->db);
    free(h);
}

int utsq_is_open(void *p) {
    if (!p) return 0;
    return ((dbh_t *)p)->db != NULL;
}

void *utsq_query_new(void *dbp) {
    if (!dbp) return NULL;
    dbh_t *h = (dbh_t *)dbp;
    qry_t *q = (qry_t *)malloc(sizeof(qry_t));
    q->db = h->db;
    q->stmt = NULL;
    q->ncols = 0;
    return q;
}

int utsq_exec(void *qp, const void *desc) {
    qry_t *q = (qry_t *)qp;
    if (!q || !q->db) return 0;
    if (q->stmt) { sqlite3_finalize(q->stmt); q->stmt = NULL; }
    int len = desc_len(desc);
    char *buf = (char *)malloc(len + 1);
    memcpy(buf, desc_data(desc), len);
    buf[len] = 0;
    int rc = sqlite3_prepare_v2(q->db, buf, -1, &q->stmt, NULL);
    free(buf);
    if (rc != SQLITE_OK) {
        fprintf(stderr, "sqlite prepare failed: %s\n", sqlite3_errmsg(q->db));
        if (q->stmt) { sqlite3_finalize(q->stmt); q->stmt = NULL; }
        return 0;
    }
    q->ncols = sqlite3_column_count(q->stmt);
    if (q->ncols == 0) {
        int r;
        do { r = sqlite3_step(q->stmt); } while (r == SQLITE_ROW);
        sqlite3_finalize(q->stmt);
        q->stmt = NULL;
        if (r != SQLITE_DONE) return 0;
    }
    return 1;
}

int utsq_next(void *qp) {
    qry_t *q = (qry_t *)qp;
    if (!q || !q->stmt) return 0;
    int rc = sqlite3_step(q->stmt);
    if (rc == SQLITE_ROW) return 1;
    return 0;
}

int utsq_column_count(void *qp) {
    qry_t *q = (qry_t *)qp;
    if (!q) return 0;
    return q->ncols;
}

const char *utsq_column_text(void *qp, int col) {
    qry_t *q = (qry_t *)qp;
    if (!q || !q->stmt) return NULL;
    const unsigned char *t = sqlite3_column_text(q->stmt, col);
    return t ? (const char *)t : NULL;
}

void utsq_query_delete(void *qp) {
    if (!qp) return;
    qry_t *q = (qry_t *)qp;
    if (q->stmt) sqlite3_finalize(q->stmt);
    free(q);
}
