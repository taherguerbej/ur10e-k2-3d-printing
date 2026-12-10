#!/usr/bin/env bash
# unpack.sh BUILD_DIR [TAG]: download the public URSim e-Series image and unpack it without docker (about 2 GB)
set -e; H=$(cd "$(dirname "$0")"; pwd); mkdir -p "$1/layers" "$1/rootfs"; cd "$1"; python3 "$H/pull.py" "${2:-5.21.3}" .
for l in layers/*.tgz; do
  # whiteouts of a layer first, then its files
  tar tzf $l 2>/dev/null | grep '/\.wh\.' | while read f; do b=$(basename "$f"); d=$(dirname "$f"); [ "$b" = ".wh..wh..opq" ] && find "rootfs/$d" -mindepth 1 -delete 2>/dev/null || rm -rf "rootfs/$d/${b#.wh.}"; done || true
  tar xzf $l -C rootfs --exclude='*/.wh.*' --exclude='dev/*' --no-same-owner
done
cp "$H/start_k2.sh" rootfs/; mv rootfs/ursim ursim.orig; echo "ready: $H/run.sh $PWD"
