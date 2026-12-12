#!/usr/bin/env bash
# Remove one worktree and its branch. Thin wrapper over the cleanup-git skill's
# script, which holds the merge proof and safety checks.
# --force attests explicit user consent for this one branch.
set -euo pipefail

FORCE=0
BRANCH=""
usage() {
	cat <<'EOF2'
Usage: cleanup-worktree.sh [--force] [branch-name]

Removes a clean worktree after a verified PR merge, Git ancestry, or equivalent
squash patch. --force requires explicit user consent to discard this branch's
commits, uncommitted files, and ignored files. Main, protected, and locked
worktrees stay.
EOF2
}
while [ "$#" -gt 0 ]; do
	case "$1" in
	--force)
		FORCE=1
		shift
		;;
	-h | --help)
		usage
		exit 0
		;;
	-*)
		echo "Error: unknown option: $1" >&2
		exit 2
		;;
	*)
		[ -z "$BRANCH" ] || {
			echo "Error: branch already set" >&2
			exit 2
		}
		BRANCH=$1
		shift
		;;
	esac
done

CLEANUP_GIT="$(dirname "${BASH_SOURCE[0]}")/../../cleanup-git/scripts/cleanup-git.sh"
[ -x "$CLEANUP_GIT" ] || {
	echo "Error: cleanup-git script not found at $CLEANUP_GIT; install the cleanup-git skill from the same package" >&2
	exit 1
}

porcelain=$(git worktree list --porcelain) || exit 1
MAIN_WT=$(awk '/^worktree /{print substr($0,10); exit}' <<<"$porcelain")
BRANCH=${BRANCH:-$(git symbolic-ref --quiet --short HEAD || true)}
[ -n "$BRANCH" ] || {
	echo "Error: detached HEAD — pass a branch"
	exit 1
}
WT=$(awk -v b="refs/heads/$BRANCH" '/^worktree /{p=substr($0,10)} $0=="branch "b{print p; exit}' <<<"$porcelain")
[ -n "$WT" ] || {
	echo "Error: no worktree for '$BRANCH'"
	exit 1
}
[ "$WT" != "$MAIN_WT" ] || {
	echo "Error: refusing MAIN worktree"
	exit 1
}

# Run from the main worktree so the target is never the current worktree.
cd "$MAIN_WT"
args=(--apply --branch "$BRANCH")
[ "$FORCE" != 1 ] || args+=(--force)
"$CLEANUP_GIT" "${args[@]}"

if [ -d "$WT" ] || git show-ref --verify --quiet "refs/heads/$BRANCH"; then
	echo "Refusing: '$BRANCH' was not fully removed (see the KEEP/skip line above). Nothing is force-removed without consent."
	echo "Explain the commits/files at risk and ask for consent before --force."
	exit 1
fi
rmdir "$(dirname "$WT")" 2>/dev/null || true
echo "Done. Worktree removed and branch handled for '$BRANCH'."
echo "Main worktree: $MAIN_WT (pull only when clean and on the integration branch)."
