/* FPDF_SaveAsCopy for pdf_save.blood. PDFium calls back for each piece of the file with types of 32 bits, and Blood's
 * function takes 64. So the pieces are collected here, where Blood looks for them: in its `FileWriter`. */
typedef unsigned long long u64;
void *realloc(void *, unsigned long);

struct writer { int version; u64 write, data, room, len; };
struct file_write { int version; int (*write)(struct file_write *, const void *, unsigned long); struct writer *to; };

static int write_block(struct file_write *f, const void *piece, unsigned long len) {
    struct writer *w = f->to;
    if (len > w->room - w->len) {
        u64 room = w->room * 2 > w->len + len ? w->room * 2 : w->len + len;
        void *data = room > 0x7fffffff ? 0 : realloc((void *)(unsigned long)w->data, room);
        if (!data) return 0;
        w->data = (unsigned long)data;
        w->room = room;
    }
    if (len) __builtin_memcpy((char *)(unsigned long)w->data + w->len, piece, len);
    w->len += len;
    return 1;
}

int real_save(void *, struct file_write *, unsigned long) __asm__("FPDF_SaveAsCopy");
int save(void *doc, struct writer *to, u64 flags) __asm__("blood$FPDF_SaveAsCopy");
int save(void *doc, struct writer *to, u64 flags) {
    struct file_write f = {1, write_block, to};
    return real_save(doc, &f, flags);
}
