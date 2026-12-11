.text
mov x9,x0
svc #0x45
cbnz w0,fail
mov x10,x1
mov x11,x2
sub sp,sp,#16
str w11,[sp]
mov x1,sp
mov w2,#1
mov x3,#0
svc #0x18
mov w4,#0xea01
cmp w0,w4
b.ne fail
mov x0,x10
svc #0x11
cbnz w0,fail
mov x1,sp
mov w2,#1
mov x3,#0
svc #0x18
cbnz w0,fail
cbnz w1,fail
mov x0,x11
svc #0x12
cbnz w0,fail
mov x0,x10
svc #0x16
cbnz w0,fail
mov x0,x11
svc #0x16
cbnz w0,fail
add sp,sp,#16
add x0,x9,#3
ret
fail:
mov x0,#999
ret
