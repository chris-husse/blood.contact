#!/usr/bin/env bash
# Whether an approved release may be published. Needs GH_TOKEN, and the GITHUB_... of a run.
set -euo pipefail
api() { gh api "repos/$GITHUB_REPOSITORY/$1" --jq "$2"; }
# GitHub makes an environment that is missing by itself, without anybody who has to approve.
[[ $(api environments/release '[.protection_rules[] | select(.type == "required_reviewers") | .reviewers[]] | length') -gt 0 ]] \
    || { echo "may-publish: nobody has to approve the environment \`release\`. Set a reviewer in the settings of the repository" >&2; exit 1; }
last=$(api 'releases?per_page=100' '[.[] | select(.draft | not)] | max_by(.created_at) | .tag_name // empty')
if [[ -n $last ]]; then
    now=$(api "compare/$last...$GITHUB_SHA" .status)
    [[ $now == ahead ]] || { echo "may-publish: $last is published, and $GITHUB_SHA is not newer ($now)" >&2; exit 1; }
fi
# All tests of this commit on `main`, which run beside the release.
while :; do
    state=$(api "commits/$GITHUB_SHA/check-runs?check_name=all%20green" '.check_runs | max_by(.id) | .conclusion // empty')
    [[ -z $state ]] || break
    echo "waiting for \`all green\`"; sleep "${WAIT:-60}"
done
[[ $state == success ]] || { echo "may-publish: \`all green\` of $GITHUB_SHA is: $state" >&2; exit 1; }
