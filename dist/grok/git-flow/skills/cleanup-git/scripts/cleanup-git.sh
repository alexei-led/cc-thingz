#!/usr/bin/env bash
# Remove merged or gone local branches and their clean worktrees.
# Dry-run by default. Pass --apply to execute, --force --branch <name> to discard one approved target.

set -euo pipefail

APPLY=false
FORCE=false
BASE_OVERRIDE=""
TARGET_BRANCH=""
PROTECTED_BRANCHES=(main master trunk develop dev)
GH_AVAILABLE=0
CLEANUP_REASON=""
CLEANUP_AHEAD=0

usage() {
	cat <<'EOF'
Usage: cleanup-git.sh [--apply] [--branch <name>] [--force] [--base <ref>]

--force requires --branch and explicit user consent for that branch: it discards
the branch's unmerged commits, uncommitted changes, and ignored files.

Dry-run by default. Removes clean worktrees and local branches whose branch is
confirmed MERGED by GitHub, merged into the detected base branch, or whose
upstream is gone.
EOF
}

while [ "$#" -gt 0 ]; do
	case "$1" in
	--apply)
		APPLY=true
		shift
		;;
	--force)
		FORCE=true
		shift
		;;
	--branch)
		shift
		[ "$#" -gt 0 ] && [ -n "$1" ] || {
			echo "Error: --branch requires a name" >&2
			exit 2
		}
		TARGET_BRANCH=$1
		shift
		;;
	--base)
		shift
		[ "$#" -gt 0 ] || {
			echo "Error: --base requires a ref" >&2
			exit 2
		}
		BASE_OVERRIDE=$1
		shift
		;;
	--base=*)
		BASE_OVERRIDE=${1#--base=}
		shift
		;;
	-h | --help)
		usage
		exit 0
		;;
	*)
		echo "Error: unknown argument: $1" >&2
		usage >&2
		exit 2
		;;
	esac
done

if $FORCE && [ -z "$TARGET_BRANCH" ]; then
	echo "Error: --force requires --branch <name>; consent is target-specific" >&2
	exit 2
fi
cd "$(git rev-parse --show-toplevel)"
if ! git fetch --all --prune --quiet; then
	if $APPLY; then
		echo "Error: git fetch --all --prune failed; refusing apply with stale refs" >&2
		exit 1
	fi
	echo "warning: git fetch --all --prune failed; dry-run uses local refs" >&2
fi

if command -v gh >/dev/null 2>&1; then
	GH_AVAILABLE=1
fi

has_ref() {
	git rev-parse --verify --quiet "$1" >/dev/null
}

base_name_for_ref() {
	local ref=$1 remote stripped
	case "$ref" in
	refs/heads/*)
		printf '%s\n' "${ref#refs/heads/}"
		return 0
		;;
	refs/remotes/*)
		stripped=${ref#refs/remotes/}
		for remote in $(git remote); do
			case "$stripped" in
			"$remote"/*)
				printf '%s\n' "${stripped#"$remote/"}"
				return 0
				;;
			esac
		done
		;;
	esac
	for remote in $(git remote); do
		case "$ref" in
		"$remote"/*)
			printf '%s\n' "${ref#"$remote/"}"
			return 0
			;;
		esac
	done
	printf '%s\n' "$ref"
}

detect_base() {
	local remote head branch candidate

	for remote in origin $(git remote | grep -vx origin); do
		head=$(git symbolic-ref --quiet --short "refs/remotes/$remote/HEAD" 2>/dev/null || true)
		[ -n "$head" ] || continue
		branch=${head#"$remote/"}
		printf '%s\t%s\n' "$head" "$branch"
		return 0
	done

	for remote in origin $(git remote | grep -vx origin); do
		for candidate in "${PROTECTED_BRANCHES[@]}"; do
			if has_ref "refs/remotes/$remote/$candidate"; then
				printf '%s\t%s\n' "$remote/$candidate" "$candidate"
				return 0
			fi
		done
	done

	for candidate in "${PROTECTED_BRANCHES[@]}"; do
		if has_ref "refs/heads/$candidate"; then
			printf '%s\t%s\n' "$candidate" "$candidate"
			return 0
		fi
	done
	return 1
}

if [ -n "$BASE_OVERRIDE" ]; then
	BASE_REF=$BASE_OVERRIDE
	BASE_NAME=$(base_name_for_ref "$BASE_REF")
else
	IFS=$'\t' read -r BASE_REF BASE_NAME < <(detect_base) || {
		echo "Error: no base branch found. Pass --base <ref>." >&2
		exit 1
	}
fi

has_ref "$BASE_REF^{commit}" || {
	echo "Error: base ref not found: $BASE_REF" >&2
	exit 1
}

CUR_BRANCH=$(git symbolic-ref --quiet --short HEAD || true)
CUR_WORKTREE=$(git rev-parse --show-toplevel)

run() {
	if $APPLY; then
		printf '+'
		printf ' %q' "$@"
		printf '\n'
		"$@"
	else
		printf 'would:'
		printf ' %q' "$@"
		printf '\n'
	fi
}

is_current_branch() {
	local branch=$1
	[ -n "$CUR_BRANCH" ] && [ "$branch" = "$CUR_BRANCH" ]
}

is_protected_branch() {
	local branch=$1 protected
	[ "$branch" = "$BASE_NAME" ] && return 0
	for protected in "${PROTECTED_BRANCHES[@]}"; do
		[ "$branch" = "$protected" ] && return 0
	done
	return 1
}

pr_lookup() {
	local branch=$1
	[ "$GH_AVAILABLE" -eq 1 ] || return 1
	local remote_url remote=origin candidate
	for candidate in $(git remote); do
		case "$BASE_REF" in
		"$candidate/"*)
			remote=$candidate
			break
			;;
		esac
	done
	remote_url=$(git remote get-url "$remote" 2>/dev/null || true)
	local repo_args=()
	[ -z "$remote_url" ] || repo_args=(--repo "$remote_url")
	gh pr view "$branch" "${repo_args[@]}" --json state,headRefOid,baseRefName,mergeCommit --template '{{printf "%s\t%s\t%s\t%s" .state .headRefOid .baseRefName .mergeCommit.oid}}' 2>/dev/null
}

merged_pr_ahead_count() {
	local branch=$1 pr_head=$2
	if [ -n "$pr_head" ] && has_ref "$pr_head^{commit}"; then
		git rev-list --count "$pr_head..$branch" 2>/dev/null || echo unknown
		return 0
	fi
	echo unknown
}

ahead_count() {
	git rev-list --count "$BASE_REF..$1" 2>/dev/null || echo unknown
}

# Fails closed: bash's `[ "unknown" -gt 0 ]` is false with only a stderr
# warning, so every ahead-count consumer must route through this helper
# instead of a bare numeric test.
is_ahead_or_unknown() {
	[ "$1" = unknown ] || [ "$1" -gt 0 ]
}

# True when the net tree change of <rev> already exists on the base branch,
# which is how a squash merge lands without sharing the branch history.
squash_merged() {
	local dir=$1 rev=$2 merge_base probe cherry
	merge_base=$(git -C "$dir" merge-base "$BASE_REF" "$rev" 2>/dev/null || true)
	[ -n "$merge_base" ] || return 1
	probe=$(git -C "$dir" -c user.name=cleanup -c user.email=cleanup@localhost \
		commit-tree "$rev^{tree}" -p "$merge_base" -m cleanup-squash-probe 2>/dev/null || true)
	[ -n "$probe" ] || return 1
	cherry=$(git -C "$dir" cherry "$BASE_REF" "$probe" 2>/dev/null || true)
	[[ "$cherry" == "- "* ]]
}

cleanup_reason_for() {
	local branch=$1 track pr_info pr_state pr_head pr_base pr_merge
	CLEANUP_REASON=""
	CLEANUP_AHEAD=0

	pr_info=$(pr_lookup "$branch" || true)
	if [ -n "$pr_info" ]; then
		IFS=$'\t' read -r pr_state pr_head pr_base pr_merge <<<"$pr_info"
		if [ "$pr_state" = "MERGED" ] && [ "$pr_base" = "$BASE_NAME" ] &&
			[[ "$pr_merge" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]] &&
			git merge-base --is-ancestor "$pr_merge" "$BASE_REF" 2>/dev/null; then
			CLEANUP_REASON="PR merged"
			CLEANUP_AHEAD=$(merged_pr_ahead_count "$branch" "$pr_head")
			return 0
		fi
	fi

	if git merge-base --is-ancestor "$branch" "$BASE_REF" 2>/dev/null; then
		CLEANUP_REASON="merged"
		CLEANUP_AHEAD=0
		return 0
	fi
	if squash_merged . "$branch"; then
		CLEANUP_REASON="squash merged"
		CLEANUP_AHEAD=0
		return 0
	fi
	track=$(git for-each-ref --format='%(upstream:track)' "refs/heads/$branch")
	if [[ "$track" == *gone* ]]; then
		CLEANUP_REASON="upstream gone"
		CLEANUP_AHEAD=$(ahead_count "$branch")
		return 0
	fi
	return 1
}

# --force --branch is explicit consent, so an unproven target is still removable.
force_reason_for() {
	CLEANUP_REASON="merge not proven, forced"
	CLEANUP_AHEAD=$(ahead_count "$1")
}

list_worktrees() {
	git worktree list --porcelain | awk '
		function flush() {
			if (path != "" && !prunable) print path "\t" kind
			path=""; kind=""; prunable=0
		}
		/^worktree / { flush(); path=substr($0, 10); next }
		/^branch / { kind=$2; sub(/^refs\/heads\//, "", kind); next }
		/^detached/ { kind="DETACHED"; next }
		/^bare/ { kind="BARE"; next }
		/^prunable/ { prunable=1; next }
		END { flush() }
	'
}

# Sets WT_STATE (clean | changes | ignored) and WT_IGNORED (top-level ignored
# entries). "changes" means tracked modifications or untracked non-ignored
# files; "ignored" means only gitignored files (.venv, node_modules, ...).
# Returns 1 when status is unreadable.
inspect_worktree() {
	local dir=$1 changes ignored
	WT_STATE=clean
	WT_IGNORED=""
	changes=$(git -C "$dir" status --porcelain --untracked-files=all 2>/dev/null) || return 1
	ignored=$(git -C "$dir" status --porcelain --ignored 2>/dev/null) || return 1
	WT_IGNORED=$(awk '/^!! /{sub(/^!! /, ""); printf "%s%s", sep, $0; sep=", "}' <<<"$ignored")
	if [ -n "$changes" ]; then
		WT_STATE=changes
	elif [ -n "$WT_IGNORED" ]; then
		WT_STATE=ignored
	fi
}

branch_in_worktree() {
	local branch=$1
	grep -Fxq "$branch" <<<"$WORKTREE_BRANCHES"
}

delete_branch() {
	local branch=$1 ahead=$2
	if is_ahead_or_unknown "$ahead"; then
		local tip
		tip=$(git rev-parse --verify "refs/heads/$branch") || return 1
		run git -c "cc-thingz.cleanupApproved=$tip" branch -D "$branch" || echo "  warning: failed to delete branch $branch" >&2
		return
	fi
	if ! $APPLY; then
		run git branch -d "$branch"
		return
	fi
	printf '+ git branch -d %q\n' "$branch"
	git branch -d "$branch" 2>/dev/null || {
		local tip
		echo "  -d refused after cleanup proof ($CLEANUP_REASON, $ahead ahead); deleting with -D."
		tip=$(git rev-parse --verify "refs/heads/$branch") || return 1
		run git -c "cc-thingz.cleanupApproved=$tip" branch -D "$branch" ||
			echo "  warning: failed to delete branch $branch" >&2
	}
}

echo "base branch: $BASE_REF"
echo "== stale worktrees =="
stale_worktrees=$(git worktree prune --dry-run -v 2>&1 || true)
if [ -z "$stale_worktrees" ]; then
	echo "  none"
else
	while IFS= read -r line; do
		[ -n "$line" ] || continue
		echo "  prune ${line#Removing }"
	done <<<"$stale_worktrees"
	run git worktree prune
fi
echo "== worktrees =="
list_worktrees | while IFS=$'\t' read -r path branch; do
	[ -n "$path" ] || continue
	[ -z "$TARGET_BRANCH" ] || [ "$branch" = "$TARGET_BRANCH" ] || continue
	if [ "$branch" = BARE ]; then
		echo "  skip $path ($branch)"
		continue
	fi
	if [ "$path" = "$CUR_WORKTREE" ]; then
		echo "  skip $path ($branch, current worktree)"
		continue
	fi
	if [ "$branch" = DETACHED ]; then
		if git worktree list --porcelain | awk -v target="$path" '/^worktree /{p=substr($0,10)} /^locked/{if(p==target) found=1} END{exit !found}'; then
			echo "  KEEP $path ($branch, locked)"
			continue
		fi
		if ! inspect_worktree "$path"; then
			echo "  KEEP $path ($branch, status unknown)"
			continue
		fi
		if [ "$WT_STATE" = changes ]; then
			echo "  KEEP $path ($branch, dirty)"
			continue
		fi
		if [ "$WT_STATE" = ignored ]; then
			echo "  KEEP $path ($branch, only ignored files: $WT_IGNORED — discarding needs user consent)"
			continue
		fi
		if ! git -C "$path" merge-base --is-ancestor HEAD "$BASE_REF" 2>/dev/null && ! squash_merged "$path" HEAD; then
			echo "  KEEP $path ($branch, unmerged)"
			continue
		fi
		echo "  remove $path ($branch, merged)"
		run git worktree remove "$path" || {
			echo "  warning: failed to remove worktree $path ($branch); leaving in place" >&2
			continue
		}
		continue
	fi
	if is_current_branch "$branch"; then
		echo "  skip $path ($branch, current branch)"
		continue
	fi
	if is_protected_branch "$branch"; then
		echo "  skip $path ($branch, protected)"
		continue
	fi
	if git worktree list --porcelain | awk -v target="$path" '/^worktree /{p=substr($0,10)} /^locked/{if(p==target) found=1} END{exit !found}'; then
		echo "  KEEP $path ($branch, locked)"
		continue
	fi
	if ! inspect_worktree "$path"; then
		echo "  KEEP $path ($branch, status unknown)"
		continue
	fi
	# --force --branch is the user's consent for this one target: it discards
	# its uncommitted and ignored files and unproven commits.
	if [ "$WT_STATE" = changes ] && ! $FORCE; then
		echo "  KEEP $path ($branch, dirty)"
		continue
	fi
	if [ "$WT_STATE" = ignored ] && ! $FORCE; then
		echo "  KEEP $path ($branch, only ignored files: $WT_IGNORED — discarding needs user consent, then --force --branch)"
		continue
	fi
	cleanup_reason_for "$branch" || true
	$FORCE && [ -z "$CLEANUP_REASON" ] && force_reason_for "$branch"
	if [ -z "$CLEANUP_REASON" ]; then
		echo "  skip $path ($branch, active)"
		continue
	fi
	if is_ahead_or_unknown "$CLEANUP_AHEAD" && ! $FORCE; then
		if [ "$CLEANUP_AHEAD" = unknown ]; then
			echo "  KEEP $path ($branch, $CLEANUP_REASON, ahead unknown — run git fetch to make the PR head reachable, or use --force)"
		else
			echo "  KEEP $path ($branch, $CLEANUP_REASON, $CLEANUP_AHEAD ahead — use --force)"
		fi
		continue
	fi
	ahead_suffix=""
	if [ "$CLEANUP_AHEAD" = unknown ]; then
		ahead_suffix=", unknown ahead"
	elif [ "$CLEANUP_AHEAD" -gt 0 ]; then
		ahead_suffix=", $CLEANUP_AHEAD ahead"
	fi
	case "$WT_STATE" in
	changes) ahead_suffix="$ahead_suffix, discarding uncommitted changes" ;;
	ignored) ahead_suffix="$ahead_suffix, discarding ignored files: $WT_IGNORED" ;;
	esac
	echo "  remove $path ($branch, $CLEANUP_REASON$ahead_suffix)"
	if $FORCE; then
		tip=$(git rev-parse --verify "refs/heads/$branch") || continue
		run git -c "cc-thingz.cleanupApproved=$tip" worktree remove --force "$path" || {
			echo "  warning: failed to remove worktree $path ($branch); leaving in place" >&2
			continue
		}
	else
		run git worktree remove "$path" || {
			echo "  warning: failed to remove worktree $path ($branch); leaving in place" >&2
			continue
		}
	fi
done

echo "== branches =="
WORKTREE_BRANCHES=$(list_worktrees | awk -F '\t' '$2 != "DETACHED" && $2 != "BARE" { print $2 }')
git for-each-ref --format='%(refname:short)' refs/heads/ | while read -r branch; do
	[ -z "$TARGET_BRANCH" ] || [ "$branch" = "$TARGET_BRANCH" ] || continue
	if is_current_branch "$branch"; then
		echo "  skip $branch (current branch)"
		continue
	fi
	if is_protected_branch "$branch"; then
		echo "  skip $branch (protected)"
		continue
	fi
	if branch_in_worktree "$branch"; then
		echo "  skip $branch (in worktree)"
		continue
	fi
	cleanup_reason_for "$branch" || true
	$FORCE && [ -z "$CLEANUP_REASON" ] && force_reason_for "$branch"
	if [ -z "$CLEANUP_REASON" ]; then
		echo "  skip $branch (active)"
		continue
	fi
	if is_ahead_or_unknown "$CLEANUP_AHEAD" && ! $FORCE; then
		if [ "$CLEANUP_AHEAD" = unknown ]; then
			echo "  KEEP $branch ($CLEANUP_REASON, ahead unknown — run git fetch to make the PR head reachable, or use --force)"
		else
			echo "  KEEP $branch ($CLEANUP_REASON, $CLEANUP_AHEAD ahead — use --force)"
		fi
		continue
	fi
	ahead_suffix=""
	if [ "$CLEANUP_AHEAD" = unknown ]; then
		ahead_suffix=", unknown ahead"
	elif [ "$CLEANUP_AHEAD" -gt 0 ]; then
		ahead_suffix=", $CLEANUP_AHEAD ahead"
	fi
	echo "  delete $branch ($CLEANUP_REASON$ahead_suffix)"
	delete_branch "$branch" "$CLEANUP_AHEAD"
done

$APPLY || echo "(dry-run — pass --apply)"
