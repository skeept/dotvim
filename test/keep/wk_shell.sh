function wk() {
  # Requires Python 3.11+ for tomllib.
  py "${CONFIG_HOME}/wk_core.py" "$@"
}

# Cached completion list; invalidated when config mtime changes
_WK_COMP_CACHE=""
_WK_COMP_CACHE_ALL=""
_WK_COMP_CACHE_MTIME=""

function _wk_comp() {
  local cur commands config_file config_mtime i w keyword_found keyword_index
  local show_all target_line escaped target_cword
  cur="${COMP_WORDS[COMP_CWORD]}"
  config_file="$HOME/.wk_config.toml"
  show_all=""

  for ((i = 1; i < COMP_CWORD; i++)); do
    if [[ "${COMP_WORDS[i]}" == "--all" ]]; then
      show_all="--all"
      break
    fi
  done

  # Invalidate cache if config has changed
  if [[ -f "$config_file" ]]; then
    config_mtime=$(stat -c %Y "$config_file" 2>/dev/null)
    if [[ "$config_mtime" != "$_WK_COMP_CACHE_MTIME" ]]; then
      _WK_COMP_CACHE=$(python3 "${CONFIG_HOME}/wk_core.py" --_complete 2>/dev/null)
      _WK_COMP_CACHE_ALL=$(python3 "${CONFIG_HOME}/wk_core.py" --_complete --all 2>/dev/null)
      _WK_COMP_CACHE_MTIME="$config_mtime"
    fi
  fi
  if [[ -n "$show_all" ]]; then
    commands="$_WK_COMP_CACHE_ALL"
  else
    commands="$_WK_COMP_CACHE"
  fi

  # Scan all words up to the cursor to see if a keyword was already entered
  keyword_found=""
  keyword_index=-1
  for ((i = 1; i < COMP_CWORD; i++)); do
    w="${COMP_WORDS[i]}"
    if [[ "$w" != -* ]]; then
      keyword_found="$w"
      keyword_index="$i"
      break
    fi
  done

  if [[ -n "$keyword_found" ]]; then
    local -a target_args
    target_line="wk"
    for ((i = keyword_index + 1; i <= COMP_CWORD; i++)); do
      target_args+=("${COMP_WORDS[i]}")
      printf -v escaped '%q' "${COMP_WORDS[i]}"
      target_line+=" ${escaped}"
    done
    target_cword=$((COMP_CWORD - keyword_index))

    mapfile -t -d $'\013' COMPREPLY < <(
      COMP_LINE="$target_line" \
      COMP_POINT="${#target_line}" \
      COMP_CWORD="$target_cword" \
      COMP_WORDBREAKS="$COMP_WORDBREAKS" \
      COMP_TYPE="${COMP_TYPE:-9}" \
      _ARGCOMPLETE=1 \
      _ARGCOMPLETE_IFS=$'\013' \
        wk --_complete-args "$keyword_found" "${target_args[@]}" \
        8>&1 9>&2 1>/dev/null 2>/dev/null
    )
    if [[ "${#COMPREPLY[@]}" -eq 0 ]]; then
      COMPREPLY=($(compgen -f -- "${cur}"))
    fi
  else
    # 1 & 2. If no keyword yet -> complete keywords or dash options
    local flags="--all --dry-run -v --verbose -i --info -h --help"
    COMPREPLY=($(compgen -W "${flags} ${commands}" -- "${cur}"))
  fi
}

complete -o filenames -F _wk_comp wk
