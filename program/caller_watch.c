/* Ends the program when nobody can read its stdout any more. See caller_watch.blood. */
#define _GNU_SOURCE
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <unistd.h>

static void *watch(void *unused) {
    (void)unused;
    for (;;) {
        /* No events are asked for, so only an error or the end of the reader is told. */
        struct pollfd out = {.fd = STDOUT_FILENO, .events = 0};
        if (poll(&out, 1, -1) < 1) continue; /* a signal came in between */
        if (out.revents & (POLLERR | POLLHUP)) _exit(1);
        return NULL;
    }
}

/* Answers 0, or what is wrong. */
int bloodparse_watch_caller(void) {
    pthread_t thread;
    sigset_t all, before;
    /* signals are for the other threads */
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, &before);
    int wrong = pthread_create(&thread, NULL, watch, NULL);
    pthread_sigmask(SIG_SETMASK, &before, NULL);
    if (wrong == 0) pthread_detach(thread);
    return wrong;
}
