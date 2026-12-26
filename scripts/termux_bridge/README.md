# BEHZAD_AI Termux Bridge v1

This is a restricted proof-of-connection between ChatGPT and the user's Termux environment.

## Install on Termux

```bash
pkg update -y
pkg install -y python git gh curl
gh auth login --hostname github.com --git-protocol https --web
mkdir -p "$HOME/behzad_bridge"
curl -fL "https://raw.githubusercontent.com/Behzadk82/BEHZAD_AI/automation/termux-bridge-v1/scripts/termux_bridge/behzad_bridge.py" -o "$HOME/behzad_bridge/behzad_bridge.py"
python "$HOME/behzad_bridge/behzad_bridge.py" --project "/storage/emulated/0/Download/BEHZAD_AI"
```

Keep the Termux process running while you want remote requests to be handled. Stop with Ctrl+C.

## Supported requests

Post a GitHub issue comment on issue #39 with one of these exact forms:

- `BEHZAD_BRIDGE {"id":"status-001","op":"status"}`
- `BEHZAD_BRIDGE {"id":"git-001","op":"git_snapshot"}`
- `BEHZAD_BRIDGE {"id":"python-001","op":"python_env"}`

The agent posts a result comment on issue #39. Request IDs must be unique.

## Security boundary

- Uses the GitHub CLI's existing authentication; no token is embedded in the script.
- Only comments authored by the repository owner are considered commands.
- Only the three read-only operations above are allowed.
- Arbitrary shell execution, database access, file mutation, Git commit/push, and PR merge are disabled.
- The agent stores processed comment IDs in a local state file under the Termux home directory.
- This is a first connection test, not yet an autonomous code-modification agent. Additional operations must be individually reviewed and allowlisted.
