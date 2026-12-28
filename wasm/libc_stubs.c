/* What PDFium's C library needs from outside, for a WebAssembly module that imports nothing. There is one thread, no
 * files, and the clock stands at 0, as in LiteParse's WebAssembly build (crates/liteparse-wasm/src/wasi_stubs.rs and
 * packages/wasm/scripts/patch-wasi-imports.js). */
typedef __SIZE_TYPE__ size_t;
typedef unsigned long long u64;

/* Memory comes from Blood's runtime, so that one allocator owns the heap. scripts/build_wasm.sh takes the C library's own
 * out. */
void *malloc(size_t);
void *calloc(size_t, size_t);
void free(void *);
int posix_memalign(void **, size_t, size_t);
void *__libc_malloc(size_t size) { return malloc(size); }
void *__libc_calloc(size_t count, size_t size) { return calloc(count, size); }
void __libc_free(void *p) { free(p); }
void *aligned_alloc(size_t align, size_t size) {
    void *p = 0;
    return posix_memalign(&p, align < 4 ? 4 : align, size) ? 0 : p;
}

/* Only weak references name it, for which `wasm-ld -r` writes a file it can't read. This makes it a strong one. */
int __wasilibc_find_relpath_alloc(const char *, const char **, char **, size_t *, int);
__attribute__((used)) static int (*const pull)(const char *, const char **, char **, size_t *, int) = __wasilibc_find_relpath_alloc;

/* One thread. */
int getpid(void) { return 1; }
int pthread_self(void) { return 1; }
int pthread_mutex_init(void *m, const void *a) { return 0; }
int pthread_mutex_lock(void *m) { return 0; }
int pthread_mutex_unlock(void *m) { return 0; }
int pthread_mutex_destroy(void *m) { return 0; }
int pthread_cond_init(void *c, const void *a) { return 0; }
int pthread_cond_signal(void *c) { return 0; }
/* Nothing could wake it. */
int pthread_cond_wait(void *c, void *m) { __builtin_trap(); }
int pthread_cond_timedwait(void *c, void *m, const void *t) { __builtin_trap(); }

enum { KEYS = 128 };
static const void *values[KEYS];
static unsigned keys;
int pthread_key_create(unsigned *key, void (*destroy)(void *)) {
    if (keys == KEYS) return 6; /* EAGAIN */
    *key = keys++;
    return 0;
}
int pthread_setspecific(unsigned key, const void *value) {
    if (key >= keys) return 28; /* EINVAL */
    values[key] = value;
    return 0;
}
void *pthread_getspecific(unsigned key) { return key < keys ? (void *)values[key] : 0; }

/* The system calls: https://github.com/WebAssembly/WASI/blob/main/legacy/preview1/docs.md */
#define WASI(name) __imported_wasi_snapshot_preview1_##name
enum { OK = 0, BADF = 8, NOENT = 44, NOSYS = 52 };

/* Files 0 to 2 are the terminal; what PDFium writes there is dropped. */
int WASI(fd_write)(int fd, const struct { const void *at; size_t len; } *parts, size_t count, size_t *written) {
    if (fd != 1 && fd != 2) return BADF;
    size_t n = 0;
    for (size_t i = 0; i < count; i++) n += parts[i].len;
    *written = n;
    return OK;
}
int WASI(fd_close)(int fd) { return (unsigned)fd <= 2 ? OK : BADF; }
int WASI(fd_fdstat_get)(int fd, unsigned char *stat) {
    if ((unsigned)fd > 2) return BADF;
    __builtin_memset(stat, 0, 24);
    stat[0] = 2; /* a character device */
    return OK;
}
int WASI(fd_fdstat_set_flags)(int fd, int flags) { return NOSYS; }
int WASI(fd_filestat_get)(int fd, void *stat) { return BADF; }
int WASI(fd_filestat_set_size)(int fd, u64 size) { return BADF; }
int WASI(fd_sync)(int fd) { return NOSYS; }
int WASI(fd_prestat_get)(int fd, void *stat) { return BADF; }
int WASI(fd_prestat_dir_name)(int fd, char *path, size_t len) { return BADF; }
int WASI(fd_read)(int fd, const void *parts, size_t count, size_t *read) { return BADF; }
int WASI(fd_readdir)(int fd, void *buf, size_t len, u64 cookie, size_t *used) { return BADF; }
int WASI(fd_seek)(int fd, long long offset, int whence, u64 *at) { return NOSYS; }
int WASI(path_filestat_get)(int fd, int flags, const char *path, size_t len, void *stat) { return NOENT; }
int WASI(path_open)(int fd, int dirflags, const char *path, size_t len, int oflags, u64 rights, u64 inheriting, int fdflags, int *opened) { return NOENT; }
int WASI(path_remove_directory)(int fd, const char *path, size_t len) { return NOSYS; }
int WASI(path_unlink_file)(int fd, const char *path, size_t len) { return NOSYS; }
int WASI(environ_sizes_get)(size_t *count, size_t *bytes) {
    *count = *bytes = 0;
    return OK;
}
int WASI(environ_get)(char **environ, char *bytes) { return OK; }
int WASI(clock_time_get)(int clock, u64 precision, u64 *time) {
    *time = 0;
    return OK;
}
_Noreturn void WASI(proc_exit)(int code) { __builtin_trap(); }
