# Shared code for the Sentry scripts. Source it, do not run it.
# The token is read from the secret file if it exists, else from 1Password.

org="city-of-helsinki"
api_root="https://sentry.io/api/0"
base_url="$api_root/organizations/$org"
token_file="/run/secrets/sentry/token"

# Parse a Sentry issue ID or URL. Set issue_id, and event_id to the event in the URL or "latest".
# Return 1 if the argument is not an issue ID or URL.
parse_issue() {
  local issue_path='issues/([0-9]+)/?(events/([0-9a-f]{32})/?)?([?#].*)?'
  if [[ "$1" =~ ^([0-9]+)$ ]]; then
    issue_id="${BASH_REMATCH[1]}"
    event_id="latest"
  elif [[ "$1" =~ ^https://$org\.sentry\.io/$issue_path$ ]] \
    || [[ "$1" =~ ^https://sentry\.io/organizations/$org/$issue_path$ ]]; then
    issue_id="${BASH_REMATCH[1]}"
    event_id="${BASH_REMATCH[3]:-latest}"
  else
    echo "Not a Sentry issue ID or URL: $1" >&2
    return 1
  fi
}

# A short ID such as TILAVARAUSPALVELU-CORE-5.
short_id_pattern='^[A-Z][A-Z0-9-]*-[0-9A-Z]+$'

# Return 1 if the argument is not an issue ID, URL or short ID. Call this before load_token.
is_issue_ref() {
  [[ "$1" =~ $short_id_pattern ]] || parse_issue "$1" 2>/dev/null
}

# Set issue_id from an issue ID, URL or short ID. A short ID needs a request, so call this after load_token.
lookup_issue() {
  if [[ "$1" =~ $short_id_pattern ]]; then
    issue_id="$(api "shortids/$1/" | jq --raw-output '.groupId')"
  else
    parse_issue "$1"
  fi
}

# Read the token from the secret file, or from 1Password if the secret directory does not exist.
# Call this after the arguments are validated.
load_token() {
  if [[ -d "${token_file%/*}" ]]; then
    if [[ ! -f "$token_file" ]]; then
      echo "The token file $token_file is missing." >&2
      exit 1
    fi
    token="$(<"$token_file")"
    # Remove a carriage return that a file with CRLF line endings leaves.
    token="${token%$'\r'}"
    if [[ -z "${token//[[:space:]]/}" ]]; then
      echo "The token file $token_file is empty." >&2
      exit 1
    fi
  else
    : "${SENTRY_ISSUE_OP_ACCOUNT:?Set SENTRY_ISSUE_OP_ACCOUNT to your 1Password account, e.g. vincit.1password.eu}"
    : "${SENTRY_ISSUE_OP_VAULT:?Set SENTRY_ISSUE_OP_VAULT to the 1Password vault that has the item, e.g. Private}"
    : "${SENTRY_ISSUE_OP_ITEM:?Set SENTRY_ISSUE_OP_ITEM to the name of the 1Password item, e.g. Sentry API PAT}"
    token="$(op read --account "$SENTRY_ISSUE_OP_ACCOUNT" "op://$SENTRY_ISSUE_OP_VAULT/$SENTRY_ISSUE_OP_ITEM/credential")"
  fi

  # Escape backslashes and double quotes for the quoted value in the curl config.
  token="${token//\\/\\\\}"
  token="${token//\"/\\\"}"
}

# Call the API. The path is relative to the organization, or to the API root if it starts with a slash.
# Extra arguments go to curl.
api() {
  local path="$1"
  local url="$base_url/$path"
  [[ "$path" != /* ]] || url="$api_root$path"
  shift
  # Pass the token through stdin so it does not show up in the process list.
  printf 'header = "Authorization: Bearer %s"\n' "$token" \
    | curl --silent --show-error --fail-with-body --max-time 30 --config - "$@" "$url"
}
