#!/bin/bash
# replaces /entrypoint.sh: no VNC, no web server, no runsvdir (needs setgroups); same Xvfb and same UR start script
rm -f /tmp/.X1-lock; Xvfb :1 -screen 0 1280x800x24 >/dev/null 2>&1 &
sleep 1; mkdir -p /ursim/.polyscope; cp /ursim/programs.$ROBOT_MODEL/license.p7b /ursim/.polyscope/ 2>/dev/null
/ursim/start-ursim.sh $ROBOT_MODEL >/ursim/polyscope.log 2>&1
