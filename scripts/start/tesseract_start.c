/* Prepares Tesseract and the C++ library when Tesseract is first used, not whenever the program starts: that has hundreds
   of settings and all kinds of text formatting to set up, which reading an Office file needs none of.

   build_start_libraries.sh takes what they do before `main` out of the list that the system runs, gives each a name, and
   writes the names to tesseract_starts.h, with the C++ library's first. All use of either comes after TessBaseAPICreate. */
#include <pthread.h>
#include <stddef.h>

typedef void (*start)(void);

/* Weak, so that a part of the libraries that the program doesn't have stays out, and is NULL here. */
#define START(n) extern const start bloodparse_start_##n __attribute__((weak, visibility("hidden")));
#include "tesseract_starts.h"
#undef START

static const start *const starts[] = {
#define START(n) &bloodparse_start_##n,
#include "tesseract_starts.h"
#undef START
};

static void run_starts(void) {
    for (size_t i = 0; i < sizeof starts / sizeof *starts; i++)
        if (starts[i]) (*starts[i])();
}

void *bloodparse_tess_create(void);

/* Tesseract's own is renamed to the above. Several pages may be read at once. */
void *TessBaseAPICreate(void) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, run_starts);
    return bloodparse_tess_create();
}
