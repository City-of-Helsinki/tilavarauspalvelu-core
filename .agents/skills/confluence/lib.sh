# Shared code for the Confluence scripts. Source it, do not run it.
# Credentials are read from the secret files or from 1Password. They are the same as for the jira skill.

base_url="https://helsinkisolutionoffice.atlassian.net/wiki"
host='https://helsinkisolutionoffice\.atlassian\.net'

# Read the credentials. Call this after the arguments are validated.
# The first route that is set up wins:
# 1. The Atlassian proxy, when ATLASSIAN_PROXY_SOCKET is set. An app or wrapper that runs the agent can provide it. It adds the login, so the scripts never see it.
# 2. The secret files, when the secret directory exists.
# 3. 1Password.
# Sets `curl_config`, the curl config lines that log the request in, and `request_url`, where the requests go.
load_credentials() {
  if [[ -n "${ATLASSIAN_PROXY_SOCKET:-}" ]]; then
    : "${ATLASSIAN_PROXY_KEY:?ATLASSIAN_PROXY_SOCKET is set but ATLASSIAN_PROXY_KEY is not}"
    local socket="${ATLASSIAN_PROXY_SOCKET//\\/\\\\}"
    socket="${socket//\"/\\\"}"
    curl_config="$(printf 'unix-socket = "%s"\nheader = "X-Proxy-Key: %s"' "$socket" "$ATLASSIAN_PROXY_KEY")"
    request_url="http://atlassian-proxy${base_url#https://*.atlassian.net}"
    return
  fi
  local secret_dir="/run/secrets/jira" user token name
  if [[ -d "$secret_dir" ]]; then
    for name in username token; do
      if [[ ! -f "$secret_dir/$name" ]]; then
        echo "The credential file $secret_dir/$name is missing. Mount both username and token." >&2
        exit 1
      fi
    done
    user="$(<"$secret_dir/username")"
    token="$(<"$secret_dir/token")"
    # Remove a carriage return that a file with CRLF line endings leaves.
    user="${user%$'\r'}"
    token="${token%$'\r'}"
    if [[ -z "${user//[[:space:]]/}" || -z "${token//[[:space:]]/}" ]]; then
      echo "A credential file in $secret_dir is empty." >&2
      exit 1
    fi
  else
    # The JIRA_ISSUE_OP_* names are the old names of the same variables.
    local account="${ATLASSIAN_OP_ACCOUNT:-${JIRA_ISSUE_OP_ACCOUNT:-}}"
    local vault="${ATLASSIAN_OP_VAULT:-${JIRA_ISSUE_OP_VAULT:-}}"
    local item="${ATLASSIAN_OP_ITEM:-${JIRA_ISSUE_OP_ITEM:-}}"
    : "${account:?Set ATLASSIAN_OP_ACCOUNT to your 1Password account, e.g. vincit.1password.eu}"
    : "${vault:?Set ATLASSIAN_OP_VAULT to the 1Password vault that has the item, e.g. Private}"
    : "${item:?Set ATLASSIAN_OP_ITEM to the name of the 1Password item, e.g. Jira API key}"
    local ref="op://$vault/$item"
    user="$(op read --account "$account" "$ref/username")"
    token="$(op read --account "$account" "$ref/credential")"
  fi

  # Escape backslashes and double quotes for the quoted value in the curl config.
  local credentials="$user:$token"
  credentials="${credentials//\\/\\\\}"
  credentials="${credentials//\"/\\\"}"
  curl_config="user = \"$credentials\""
  request_url="$base_url"
}

api() {
  # Pass credentials through stdin so they do not show up in the process list.
  printf '%s\n' "$curl_config" \
    | curl --silent --show-error --fail-with-body --max-time 30 --config - "$request_url/$1"
}

# Fetch all pages of a v2 list endpoint. Print the merged results array.
api_all_v2() {
  local path="$1" results="[]" batch next
  while [[ -n "$path" ]]; do
    batch="$(api "$path")"
    results="$(jq --slurp '.[0] + .[1].results' <(printf '%s' "$results") <(printf '%s' "$batch"))"
    next="$(jq -r '._links.next // empty' <<<"$batch")"
    next="${next#/}"
    path="${next#wiki/}"
  done
  printf '%s' "$results"
}
