#!/bin/bash

mode=update
if [[ ${1:-} == --list-remotes ]]; then
  mode=list-remotes
  shift
fi

root=${1:-.}
label=${2:-}
if [[ ! -d "$root" ]]; then
  printf 'Plugin directory does not exist: %s\n' "$root" >&2
  exit 2
fi

if ! cd -- "$root"; then
  printf 'Could not enter plugin directory: %s\n' "$root" >&2
  exit 2
fi

shopt -s nullglob
status=0
found=0

for path in */; do
  folder=${path%/}
  metadata=''

  if [[ -e "$folder/.git" ]]; then
    metadata="$folder/.git"
  elif [[ -e "$folder/._git" ]]; then
    metadata="$folder/._git"
  fi

  if [[ $mode == list-remotes ]]; then
    plugin_path=${label:+$label/}$folder
    if [[ -z $metadata ]]; then
      printf '%s\t-\tno-git-metadata\n' "$plugin_path"
      continue
    fi

    if [[ -d $metadata ]]; then
      remote=$(git config --file "$metadata/config" --get-all remote.origin.url)
      remote_status=$?
    else
      remote=$(git -C "$folder" config --get-all remote.origin.url)
      remote_status=$?
    fi
    if [[ $remote_status -ne 0 || -z $remote ]]; then
      printf '%s\t-\tno-origin\n' "$plugin_path"
      continue
    fi

    while IFS= read -r url; do
      [[ -n $url ]] && printf '%s\t%s\tok\n' "$plugin_path" "$url"
    done <<< "$remote"
    found=1
    continue
  fi

  if [[ ! -e "$folder/.git" && -e "$folder/._git" ]]; then
    if ! mv -- "$folder/._git" "$folder/.git"; then
      printf 'Could not restore Git metadata for %s\n' "$folder" >&2
      status=1
      continue
    fi
  fi

  if [[ ! -e "$folder/.git" ]]; then
    continue
  fi

  if ! git -C "$folder" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    continue
  fi

  found=1
  printf '\n>>> git >>> %s\n' "$folder"
  if ! git -C "$folder" pull; then
    printf '!!! git pull failed: %s\n' "$folder" >&2
    status=1
  fi
done

if [[ $found -eq 0 ]]; then
  printf 'No Git plugin checkouts found in %s\n' "$root"
fi

exit "$status"
