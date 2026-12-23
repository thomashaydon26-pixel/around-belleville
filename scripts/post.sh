#!/bin/bash
# post.sh BRANCH FILE NAME: puts one file on its own branch, replacing the last one, so no history builds up
set -e
d=$(mktemp -d); cp "$2" "$d/$3"; cd "$d"
git init -q -b "$1" && git add "$3"
git -c user.name="$1" -c user.email="$1@users.noreply.github.com" commit -qm "Update $1"
git push -qf "$REPO" "$1"
