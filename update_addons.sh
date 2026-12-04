#!/bin/sh

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
UPDATER="$SCRIPT_DIR/pack/bundle/opt/move2_git.sh"
status=0

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--list-remotes" ] && [ "$1" != "--plug" ]; }; then
  printf 'Usage: %s [--list-remotes|--plug]\n' "$0" >&2
  exit 2
fi

if [ "$1" = "--plug" ]; then
  exec vim -Nu "$SCRIPT_DIR/update_addons.vim"
fi

if [ "$1" = "--list-remotes" ]; then
  printf 'plugin_path\torigin_url\tstatus\n'
  for group in start opt; do
    addon_dir="$SCRIPT_DIR/pack/bundle/$group"
    if [ ! -d "$addon_dir" ]; then
      printf 'Skipping missing directory: %s\n' "$addon_dir" >&2
      continue
    fi
    if ! bash "$UPDATER" --list-remotes "$addon_dir" "pack/bundle/$group"; then
      status=1
    fi
  done
  exit "$status"
fi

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
