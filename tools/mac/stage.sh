# Sourced from the physical checkout root by build.sh and release.sh.
mac_stage_id() {
  if [[ $OSTYPE == darwin* ]]; then
    stat -f '%d:%i' "$1"
  else
    stat -c '%d:%i' "$1"
  fi
}

discard_mac_stage() {
  # Leave a renamed or replaced output alone, including redirected parents.
  [[ -d "$1" && ! -L "$1" && $(cd -P "$1" && pwd -P) == "$1" &&
     -n "$2" && $(mac_stage_id "$1") == "$2" ]] || return 1
  rm -rf -- "$1"
}

stage_mac_output() {
  local dir
  [[ $1 == build || $1 == release ]] || return 1
  for dir in "$PWD/artifacts" "$PWD/artifacts/mac.noindex"; do
    if [[ -L "$dir" ]]; then
      echo "Refusing symlink in Mac staging path: $dir" >&2
      return 1
    fi
    mkdir -p "$dir" || return 1
  done
  out=$(mktemp -d "$dir/BakTune-$1.XXXXXXXX")
  stage_id=$(mac_stage_id "$out")
  trap 'discard_mac_stage "$out" "$stage_id"' EXIT
}
