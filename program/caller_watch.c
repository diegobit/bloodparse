/* Ends the program when nobody can read its stdout any more. See caller_watch.blood. */
#define _GNU_SOURCE
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <unistd.h>
#ifdef __APPLE__
#include <errno.h>
#include <sys/event.h>

/* On macOS poll tells nothing when no events are asked for, and with POLLIN it also gives a socket up whose reader only
   won't write to it, as Node's never do. A kqueue tells those apart. */
static void *watch(void *unused) {
    (void)unused;
    struct kevent out, news;
    int queue = kqueue();
    if (queue < 0) return NULL;
    /* EV_CLEAR: told once whenever there is room again, and not all the time */
    EV_SET(&out, STDOUT_FILENO, EVFILT_WRITE, EV_ADD | EV_CLEAR, 0, 0, NULL);
    while (kevent(queue, &out, 1, NULL, 0, NULL) < 0) {
        if (errno == EINTR) continue;
        close(queue); /* nothing with a reader, such as /dev/null */
        return NULL;
    }
    for (;;) {
        if (kevent(queue, NULL, 0, &news, 1, NULL) == 1 && (news.flags & EV_EOF)) _exit(1);
    }
}
#else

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
#endif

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
