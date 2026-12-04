set nocompatible
set noloadplugins

let s:config_root = expand('<sfile>:p:h')
let s:bundle_root = s:config_root . '/pack/bundle'
let s:plugin_count = 0

call plug#begin(s:config_root . '/plugged-addon-updater')

for s:group in ['start', 'opt']
  let s:group_root = s:bundle_root . '/' . s:group
  if !isdirectory(s:group_root)
    continue
  endif

  for s:plugin_dir in glob(s:group_root . '/*', 0, 1)
    if !isdirectory(s:plugin_dir)
      continue
    endif

    let s:git_meta = s:plugin_dir . '/.git'
    let s:hidden_git_meta = s:plugin_dir . '/._git'
    if !isdirectory(s:git_meta) && !filereadable(s:git_meta)
      if !isdirectory(s:hidden_git_meta) && !filereadable(s:hidden_git_meta)
        continue
      endif
      if rename(s:hidden_git_meta, s:git_meta) != 0
        echomsg 'Skipping ' . s:plugin_dir . ': could not restore ._git'
        continue
      endif
    endif

    let s:remote = system('git -C ' . shellescape(s:plugin_dir) . ' config --get remote.origin.url')
    if v:shell_error != 0
      echomsg 'Skipping ' . s:plugin_dir . ': no origin remote'
      continue
    endif
    let s:remote = substitute(s:remote, '\n\+$', '', '')
    if empty(s:remote)
      echomsg 'Skipping ' . s:plugin_dir . ': empty origin remote'
      continue
    endif

    let s:plugin_name = s:group . '-' . fnamemodify(s:plugin_dir, ':t')
    call plug#(s:remote, {'dir': s:plugin_dir, 'as': s:plugin_name})
    let s:plugin_count += 1
  endfor
endfor

call plug#end()

if s:plugin_count == 0
  echomsg 'No Git plugin checkouts found under ' . s:bundle_root
endif
