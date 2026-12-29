/* Finds the functions for late_library.S. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <stdio.h>
#include <unistd.h>

struct slot {
    void *function;
    unsigned char library; /* its place in `names` */
    char name[];
};

/* What the system says when a library that a program needs isn't there, and its exit code. */
static void stop(void) {
    fprintf(stderr, "%s: error while loading shared libraries: %s\n", program_invocation_name, dlerror());
    _exit(127);
}

/* Looked for where the system looks for a program's libraries, with the folder that build_packages.sh names in it. */
static const char *const names[] = {"libpdfium.so", "libm.so.6"};

/* Two threads may both come here: they write the same. */
__attribute__((visibility("hidden"))) void bloodparse_find_function(struct slot *slot) {
    static void *libraries[sizeof names / sizeof *names];
    void *opened = __atomic_load_n(&libraries[slot->library], __ATOMIC_ACQUIRE);
    if (!opened) {
        opened = dlopen(names[slot->library], RTLD_NOW | RTLD_LOCAL);
        if (!opened) stop();
        __atomic_store_n(&libraries[slot->library], opened, __ATOMIC_RELEASE);
    }
    void *function = dlsym(opened, slot->name);
    if (!function) stop();
    __atomic_store_n(&slot->function, function, __ATOMIC_RELEASE);
}
