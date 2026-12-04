#!/bin/sh

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
UPDATER="$SCRIPT_DIR/pack/bundle/opt/move2_git.sh"
status=0

for group in start opt; do
  addon_dir="$SCRIPT_DIR/pack/bundle/$group"
  if [ ! -d "$addon_dir" ]; then
    printf 'Skipping %s (directory does not exist)\n' "$addon_dir"
    continue
  fi

  printf '\n=== Updating plugins in %s ===\n' "$addon_dir"
  if ! bash "$UPDATER" "$addon_dir"; then
    status=1
  fi
done

printf '\n=== Repository status ===\n'
git -C "$SCRIPT_DIR" status --short
exit "$status"
