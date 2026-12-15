#!/bin/bash
set -eu
if [[ -n "${TLA2TOOLS_JAR:-}" && "$TLA2TOOLS_JAR" != /* ]]; then
    TLA2TOOLS_JAR="$PWD/$TLA2TOOLS_JAR"
fi
if [[ -z "${JAVA_HOME:-}" ]] && command -v mise >/dev/null; then
    JAVA_HOME=$(mise where java 2>/dev/null || true)
fi
cd "$(dirname "$0")"
java_bin="${JAVA_HOME:+$JAVA_HOME/bin/}java"
jar="${TLA2TOOLS_JAR:-$HOME/.local/share/mise/installs/http-tla2tools/1.7.4/tla2tools.jar}"
if [[ ! -f "$jar" ]]; then echo "Set TLA2TOOLS_JAR to the absolute path of tla2tools.jar" >&2; exit 1; fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp Review.* "$tmp/"
cd "$tmp"
run(){
    "$java_bin" -Xmx512m -XX:+UseParallelGC -cp "$jar" tlc2.TLC -workers 1 -metadir "$1" -config "$1.cfg" Review
}
run Review
# Negative controls must fail on the intended invariant, not on a parser error.
for guard in GuardAtomic GuardRevision GuardPublish GuardFlag; do
    case "$guard" in
        GuardAtomic) expected="uncommitted recovery" ;;
        GuardRevision) expected="stale save" ;;
        GuardPublish) expected="stale output" ;;
        GuardFlag) expected="unresolved output" ;;
    esac
    sed "s/$guard = TRUE/$guard = FALSE/" Review.cfg >"$guard.cfg"
    if run "$guard" >"$guard.log" 2>&1 || ! grep -q "Invariant Safety is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    grep -Fq "bad = \"$expected\"" "$guard.log"
    echo "$guard disabled: expected counterexample"
    grep 'bad = "' "$guard.log" | tail -1
done
