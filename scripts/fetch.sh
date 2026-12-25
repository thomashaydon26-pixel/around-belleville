#!/bin/bash
# fetch.sh BRANCH: gets a branch into FETCH_HEAD. Ends with 0 if it worked, 2 if there is no such branch yet, and 1 if GitHub did not answer.
# The last two must never be mixed up: starting empty because of a bad connection would throw away everything kept so far.
cd "$(git rev-parse --show-toplevel)"
for s in 0 5 15 30; do
  sleep $s; timeout 60 git ls-remote --exit-code -q origin "refs/heads/$1" > /dev/null; c=$?
  if [ $c = 2 ]; then exit 2; fi
  if [ $c = 0 ] && timeout 120 git fetch -q --depth=1 origin "$1"; then exit 0; fi
  echo "GitHub did not hand over the $1 branch, trying again" >&2
done
exit 1
