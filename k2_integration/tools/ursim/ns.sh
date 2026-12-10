#!/bin/bash
# ns.sh COMMAND ...: run a command inside the URSim network namespace (loopback only)
U=$(pgrep -x URControl | head -1); exec nsenter -t $U -U --preserve-credentials -n -- "$@"
