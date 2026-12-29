/* Finds PDFium's functions for late_library.S. */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h> /* getprogname */
#include <unistd.h>

struct slot {
    void *function;
    char name[];
};

/* Where PDFium is: beside the program, as in the packages, or else in the checkout that the program was built in.
   build_packages.sh empties the second, which it finds by the mark before it. Volatile, so that the program reads it. */
static const char volatile built_with[] = "bloodparse looks for PDFium in:" PDFIUM;
enum { MARK = sizeof "bloodparse looks for PDFium in:" - 1 };

/* What to say when PDFium isn't there. The exit code is the one that Linux gives. */
static void stop(void) {
    const char *why = dlerror();
    fprintf(stderr, "%s: Library not loaded: %s\n", getprogname(), why ? why : "libpdfium.dylib");
    _exit(127);
}

/* Two threads may both come here: they write the same. */
__attribute__((visibility("hidden"))) void bloodparse_find_function(struct slot *slot) {
    static void *library;
    void *opened = __atomic_load_n(&library, __ATOMIC_ACQUIRE);
    if (!opened) {
        opened = dlopen("@loader_path/libpdfium.dylib", RTLD_NOW | RTLD_LOCAL);
        if (!opened && built_with[MARK]) opened = dlopen((const char *)&built_with[MARK], RTLD_NOW | RTLD_LOCAL);
        if (!opened) stop();
        __atomic_store_n(&library, opened, __ATOMIC_RELEASE);
    }
    void *function = dlsym(opened, slot->name);
    if (!function) stop();
    __atomic_store_n(&slot->function, function, __ATOMIC_RELEASE);
}
