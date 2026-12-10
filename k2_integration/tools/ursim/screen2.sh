#!/bin/bash
# (re)start a second virtual screen (:2, for RViz videos) inside the simulator's namespace
for p in $(pgrep -x Xvfb); do tr '\0' ' ' < /proc/$p/cmdline | grep -q ' :2 ' && kill $p; done; sleep 1
U=$(pgrep -x URControl | head -1)
setsid nsenter -t $U -U --preserve-credentials -m -n -r -w env PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin Xvfb :2 -screen 0 1280x840x24 +extension GLX > /tmp/k2_xvfb2.log 2>&1 &
sleep 1.5; for p in $(pgrep -x Xvfb); do tr '\0' ' ' < /proc/$p/cmdline; echo; done
