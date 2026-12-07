#!/usr/bin/env bash
# Run with bash, gh authenticated as the repo owner, and jq installed.
set -euo pipefail

repo=incRED1bl/Ski-Resorts
ruleset="Ski-Resorts: main"
api() { gh api --hostname github.com "$@"; }

settings=$(api "repos/$repo")
if ! jq -e '.permissions.admin' <<<"$settings" >/dev/null; then
  echo "Administrator access to $repo is required." >&2
  exit 1
fi
if ! jq -e '.allow_squash_merge and (.allow_merge_commit or .allow_rebase_merge | not)' <<<"$settings" >/dev/null; then
  api -X PATCH "repos/$repo" -F allow_squash_merge=true -F allow_merge_commit=false -F allow_rebase_merge=false >/dev/null
fi

collaborators=$(api --paginate "repos/$repo/collaborators?per_page=100")
if ! jq -se 'any(.[][]; (.login | ascii_downcase) == "levonidor" and .permissions.push)' <<<"$collaborators" >/dev/null; then
  invitations=$(api --paginate "repos/$repo/invitations?per_page=100")
  if ! jq -se 'any(.[][]; (.invitee.login // "" | ascii_downcase) == "levonidor")' <<<"$invitations" >/dev/null; then
    api -X PUT "repos/$repo/collaborators/Levonidor" -f permission=push >/dev/null
  fi
fi

checks=$(api "repos/$repo/commits/main/check-runs?check_name=ci&filter=latest&per_page=100")
app_id=$(jq -r '[.check_runs[] | select(.app.slug == "github-actions" and .name == "ci")]
  | max_by(.id) | select(.conclusion == "success") | .app.id' <<<"$checks")
if [[ -z "$app_id" ]]; then
  echo "Await a successful GitHub Actions ci run on the current main commit, then rerun this script." >&2
  exit 1
fi

spec=$(jq -n --arg name "$ruleset" --argjson app "$app_id" '{
  name: $name, target: "branch", enforcement: "active", bypass_actors: [],
  conditions: {ref_name: {include: ["refs/heads/main"], exclude: []}},
  rules: [
    {type: "deletion"}, {type: "non_fast_forward"}, {type: "required_linear_history"},
    {type: "pull_request", parameters: {
      required_approving_review_count: 0, required_review_thread_resolution: true,
      dismiss_stale_reviews_on_push: false, require_code_owner_review: false,
      require_last_push_approval: false, allowed_merge_methods: ["squash"]
    }},
    {type: "required_status_checks", parameters: {
      required_status_checks: [{context: "ci", integration_id: $app}],
      strict_required_status_checks_policy: true
    }}
  ]
}')
rulesets=$(api --paginate "repos/$repo/rulesets?includes_parents=false&per_page=100")
id=$(jq -sr --arg name "$ruleset" 'add | map(select(.name == $name)) |
  if length > 1 then error("Multiple rulesets have the managed name") else .[0].id // empty end' <<<"$rulesets")
if [[ -z "$id" ]]; then
  api -X POST "repos/$repo/rulesets" --input - <<<"$spec" >/dev/null
else
  current=$(api "repos/$repo/rulesets/$id")
  if ! jq -e --argjson spec "$spec" '.target == $spec.target and .conditions == $spec.conditions' <<<"$current" >/dev/null; then
    echo "Ruleset $id already uses the managed name for a different target. Inspect it before retrying." >&2
    exit 1
  fi
  if ! jq -e --argjson spec "$spec" 'contains($spec) and (.bypass_actors | length == 0)' <<<"$current" >/dev/null; then
    api -X PUT "repos/$repo/rulesets/$id" --input - <<<"$spec" >/dev/null
  fi
fi
echo "Configured squash merging, Levonidor's access or invitation, and the main ruleset for $repo."
