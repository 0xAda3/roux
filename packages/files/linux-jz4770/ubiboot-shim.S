	.set	noreorder
	.set	mips32r2
	.text
	.globl	_start
_start:
	bal	1f
	nop
1:	addiu	$t0, $ra, payload - 1b
	li	$t1, 0x1fffffff
	and	$t0, $t0, $t1
	lui	$t1, 0xa000
	or	$t0, $t0, $t1
	li	$t2, (SHIM_DEST & 0x1fffffff) | 0xa0000000
	li	$t3, SHIM_SIZE
	addu	$t3, $t2, $t3
2:	lw	$t4, 0($t0)
	addiu	$t0, $t0, 4
	sw	$t4, 0($t2)
	addiu	$t2, $t2, 4
	bne	$t2, $t3, 2b
	nop
	li	$t2, SHIM_DEST
	li	$t3, SHIM_SIZE
	addu	$t3, $t2, $t3
3:	cache	0x10, 0($t2)
	addiu	$t2, $t2, 32
	bne	$t2, $t3, 3b
	nop
	sync
	li	$t9, SHIM_DEST
	jr.hb	$t9
	nop
	.balign	16
payload:
