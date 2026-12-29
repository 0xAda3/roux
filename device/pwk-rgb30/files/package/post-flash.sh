MUOS_ROOT=/muos-root
MUOS_BOOT=
while read -r MUOS_DEVICE MUOS_MOUNT MUOS_REST; do
	[ "$MUOS_MOUNT" != /flash ] || MUOS_BOOT=$MUOS_DEVICE
done </proc/mounts
MUOS_CONF=/flash/extlinux/extlinux.conf
if [ ! -e /sys/bus/i2c/drivers/fan53555-regulator/0-001c ] && grep -q 'FDTDIR /$' "$MUOS_CONF"; then
	mount -o remount,rw /flash
	sed -i 's|FDTDIR /$|FDT /rk3566-rgb30-v2.dtb|' "$MUOS_CONF"
	mount -o remount,ro /flash
	sync
	if ! grep -q 'FDTDIR /$' "$MUOS_CONF"; then
		echo b >/proc/sysrq-trigger
		/usr/bin/busybox reboot -f
	fi
fi
echo 0 >/proc/sys/kernel/printk
mkdir -p "$MUOS_ROOT"
if mount -t ext4 -o rw,noatime "${MUOS_BOOT%3}4" "$MUOS_ROOT" && [ -x "$MUOS_ROOT/sbin/init" ]; then
	umount -l /flash
	for MUOS_MOVE in dev proc sys run; do
		[ -d "/$MUOS_MOVE" ] && [ -d "$MUOS_ROOT/$MUOS_MOVE" ] && /usr/bin/busybox mount --move "/$MUOS_MOVE" "$MUOS_ROOT/$MUOS_MOVE"
	done
	exec /usr/bin/busybox switch_root -c /dev/null "$MUOS_ROOT" /sbin/init
fi
