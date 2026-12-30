#!/bin/bash
# Used by the build: replaces branch $1 with the screenshots in `shots`, and file $2 if given.
test -d shots || exit 0
if [ -n "${2:-}" ]; then cp "$2" shots/; fi
cd shots && git init -q && git checkout -q -b "$1" && git add . && git -c user.name=ci -c user.email=ci@localhost commit -qm "$1" &&
git push -qf "https://x-access-token:$TOKEN@github.com/$GITHUB_REPOSITORY" "$1"
