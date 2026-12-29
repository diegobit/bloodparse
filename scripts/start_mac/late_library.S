/* Loads PDFium when one of its functions is first called, for macOS on Apple Silicon. What start/late_library.S does for
   Linux: each function jumps through a slot, which first leads to `first_call`. That has `bloodparse_find_function`
   (late_library.c) put the real function there. Arguments stay in the registers and on the stack.

   build_start_library_mac.sh writes one line `LATER name` for each function. */

.macro LATER name
    .text
    .globl _\name
    .p2align 2
_\name:
    adrp x16, slot_\name@PAGE
    add x16, x16, slot_\name@PAGEOFF
    ldr x17, [x16]
    br x17

    .data
    .p2align 3
slot_\name:
    .quad first_call
    .asciz "\name"
.endm

    .subsections_via_symbols
    .text
    .p2align 2
first_call: /* with the slot in x16 */
    .cfi_startproc
    stp x29, x30, [sp, #-224]!
    .cfi_def_cfa_offset 224
    .cfi_offset w29, -224
    .cfi_offset w30, -216
    mov x29, sp
    stp x0, x1, [sp, #16]
    stp x2, x3, [sp, #32]
    stp x4, x5, [sp, #48]
    stp x6, x7, [sp, #64]
    stp x8, x16, [sp, #80]
    stp q0, q1, [sp, #96]
    stp q2, q3, [sp, #128]
    stp q4, q5, [sp, #160]
    stp q6, q7, [sp, #192]
    mov x0, x16
    bl _bloodparse_find_function
    ldp q6, q7, [sp, #192]
    ldp q4, q5, [sp, #160]
    ldp q2, q3, [sp, #128]
    ldp q0, q1, [sp, #96]
    ldp x8, x16, [sp, #80]
    ldp x6, x7, [sp, #64]
    ldp x4, x5, [sp, #48]
    ldp x2, x3, [sp, #32]
    ldp x0, x1, [sp, #16]
    ldp x29, x30, [sp], #224
    .cfi_def_cfa_offset 0
    .cfi_restore w29
    .cfi_restore w30
    ldr x17, [x16]
    br x17
    .cfi_endproc

