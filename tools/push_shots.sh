#!/bin/bash
# Used by the build: replaces branch $1 with the screenshots in `shots`, and file $2 if given.
# A pull request gets branches of its own.
test -d shots || exit 0
branch="$1${GITHUB_HEAD_REF:+-$GITHUB_HEAD_REF}"
if [ -n "${2:-}" ]; then cp "$2" shots/; fi
cd shots && git init -q && git checkout -q -b "$branch" && git add . && git -c user.name=ci -c user.email=ci@localhost commit -qm "$branch" &&
git push -qf "https://x-access-token:$TOKEN@github.com/$GITHUB_REPOSITORY" "$branch"
