#!/usr/bin/env bash
# URSim e-Series without docker: private user, mount, pid and network namespaces (loopback only). Usage: run.sh BUILD_DIR [UR10]   (BUILD_DIR as filled by unpack.sh)
cd "$1"; shift; export MODEL=${1:-UR10}
exec unshare -Urmpfn --kill-child --propagation private bash -c '
R=$PWD/rootfs; rm -rf $R/ursim; cp -a ursim.orig $R/ursim; ip link set lo up 2>/dev/null || python3 - <<P
import fcntl,socket,struct
s=socket.socket(); r=struct.pack("16sh",b"lo",1|64); fcntl.ioctl(s,0x8914,r)
P
mount --bind $R $R; mkdir -p $R/proc $R/dev $R/sys $R/tmp; mount -t proc proc $R/proc; mount -t tmpfs tmpfs $R/tmp; chmod 1777 $R/tmp; mount -t tmpfs -o mode=755 tmpfs $R/dev; mkdir -p $R/dev/shm $R/dev/pts
for d in null zero full random urandom tty; do touch $R/dev/$d; mount --bind /dev/$d $R/dev/$d; done
mount -t tmpfs tmpfs $R/dev/shm; ln -s /proc/self/fd $R/dev/fd; ln -s /proc/self/fd/0 $R/dev/stdin; ln -s /proc/self/fd/1 $R/dev/stdout; ln -s /proc/self/fd/2 $R/dev/stderr
echo $$ > pid.inner
exec env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/ursim/usr/bin TZ=Europe/Copenhagen HOME=/ursim DISPLAY=:1 JAVA_HOME=/usr/lib/jvm/jdk1.8.0_371 VERSION=5.21.3 ROBOT_MODEL=$MODEL LD_LIBRARY_PATH=:/opt/urtool-3.0/lib LOG_OUTPUT=none chroot $R /start_k2.sh'
