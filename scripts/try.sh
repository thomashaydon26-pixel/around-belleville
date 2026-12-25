#!/bin/bash
# try.sh COMMAND...: runs it, and if it fails tries three more times. GitHub sometimes refuses a download or an upload for a moment.
for s in 5 15 30; do "$@" && exit 0; echo "Did not work, trying again in $s seconds"; sleep $s; done
exec "$@"
