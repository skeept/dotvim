function wk() {
  # Requires Python 3.11+ for tomllib.
  py "${CONFIG_HOME}/wk_core.py" "$@"
}

# Cached completion list; invalidated when config mtime changes
_WK_COMP_CACHE=""
_WK_COMP_CACHE_ALL=""
_WK_COMP_CACHE_MTIME=""

function _wk_comp() {
  local cur commands config_file config_mtime i w keyword_found show_all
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
  for ((i = 1; i < COMP_CWORD; i++)); do
    w="${COMP_WORDS[i]}"
    if [[ "$w" != -* ]]; then
      keyword_found="$w"
      break
    fi
  done

  if [[ -n "$keyword_found" ]]; then
    # 3. If a keyword is specified -> complete with files from current folder
    COMPREPLY=($(compgen -f -- "${cur}"))
  else
    # 1 & 2. If no keyword yet -> complete keywords or dash options
    local flags="--all --dry-run -v --verbose -i --info -h --help"
    COMPREPLY=($(compgen -W "${flags} ${commands}" -- "${cur}"))
  fi
}

complete -F _wk_comp wk
