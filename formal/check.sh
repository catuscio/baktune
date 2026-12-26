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
cp LaunchFrame.* AnalysisPacks.* SetupTempo.* TimingPlan.* Persistence.* Migration.* IPC.* AppLifecycle.* EngineSupervisor.* Update.* Inspection.* Evidence.* Authorization.* Review.* Projects.* Draft.* Release.* Relay.* Reuse.* Layout.* Performance.* Sharing.* Launch.* Conversation.* "$tmp/"
cd "$tmp"
run(){
    "$java_bin" -Xmx512m -XX:+UseParallelGC -cp "$jar" tlc2.TLC -workers 1 -metadir "$1" -config "$1.cfg" "${2:-Review}"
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
run Draft Draft
for guard in CheckToken CheckProject CheckRender; do
    case "$guard" in
        CheckToken) expected="stale draft" ;;
        CheckProject) expected="stale project" ;;
        CheckRender) expected="lost draft" ;;
    esac
    sed "s/$guard = TRUE/$guard = FALSE/" Draft.cfg >"$guard.cfg"
    if run "$guard" Draft >"$guard.log" 2>&1 || ! grep -q "Invariant Safety is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    grep -Fq "bad = \"$expected\"" "$guard.log"
    echo "$guard disabled: expected counterexample ($expected)"
done
run Projects Projects
for guard in CheckDigest CheckCancel CheckSource; do
    case "$guard" in
        CheckDigest) expected="invalid hit" ;;
        CheckCancel) expected="cancelled write" ;;
        CheckSource) expected="changed source" ;;
    esac
    sed "s/$guard = TRUE/$guard = FALSE/" Projects.cfg >"$guard.cfg"
    if run "$guard" Projects >"$guard.log" 2>&1 || ! grep -q "Invariant Safety is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    grep -Fq "bad = \"$expected\"" "$guard.log"
    echo "$guard disabled: expected counterexample ($expected)"
done
run Release Release
for guard in RequireFiles RequireSnapshot PreserveOld; do
    sed "s/$guard = TRUE/$guard = FALSE/" Release.cfg >"$guard.cfg"
    if run "$guard" Release >"$guard.log" 2>&1 || ! grep -q "Invariant Safety is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample"
done
run Relay Relay
for guard in CheckOwner CheckEpoch CheckDelivery; do
    sed "s/$guard = TRUE/$guard = FALSE/" Relay.cfg >"$guard.cfg"
    if run "$guard" Relay >"$guard.log" 2>&1 || ! grep -q "Invariant Safety is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample"
done
run Authorization Authorization
for guard in UserOnly CheckInputs RejectFailed RejectUnknown BindOutput HonorCancel AtomicPublish; do
    case "$guard" in
        UserOnly) expected=UserApproval ;;
        CheckInputs) expected=Fresh ;;
        RejectFailed|RejectUnknown) expected=Passed ;;
        BindOutput) expected=SameOutput ;;
        HonorCancel) expected=NoCancelledDelivery ;;
        AtomicPublish) expected=Complete ;;
    esac
    sed "s/$guard = TRUE/$guard = FALSE/" Authorization.cfg >"$guard.cfg"
    if run "$guard" Authorization >"$guard.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample ($expected)"
done
run Evidence Evidence
for guard in CheckPair CheckSafe CheckLoss CheckGain CheckScope CheckHashes CheckBlind CheckAudio CheckCredit; do
    case "$guard" in
        CheckPair) expected=CompletePair ;;
        CheckSafe) expected=Safety ;;
        CheckLoss) expected=NoLoss ;;
        CheckGain) expected=Benefit ;;
        CheckScope) expected=Independent ;;
        CheckHashes) expected=Bound ;;
        CheckBlind) expected=Blind ;;
        CheckAudio) expected=AudioVerified ;;
        CheckCredit) expected=Attributed ;;
    esac
    sed "s/$guard = TRUE/$guard = FALSE/" Evidence.cfg >"$guard.cfg"
    if run "$guard" Evidence >"$guard.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample ($expected)"
done

run Inspection Inspection
for guard in ResetOnStart RequireBoth OnlySuccessful BindReceipt; do
    sed "s/$guard = TRUE/$guard = FALSE/" Inspection.cfg >"$guard.cfg"
    if run "$guard" Inspection >"$guard.log" 2>&1 || ! grep -Fq "Invariant Supported is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample (Supported)"
done

run Reuse Reuse
for guard in SortBySource RetainFarthest RequireChange; do
    sed "s/$guard = TRUE/$guard = FALSE/" Reuse.cfg >"$guard.cfg"
    if run "$guard" Reuse >"$guard.log" 2>&1 || ! grep -Fq "Invariant Exact is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample (Exact)"
done

run Layout Layout
for guard in SelectedOnly KeepRepeatedRoles KeepSides; do
    sed "s/$guard = TRUE/$guard = FALSE/" Layout.cfg >"$guard.cfg"
    if run "$guard" Layout >"$guard.log" 2>&1 || ! grep -Fq "Invariant Faithful is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "$guard disabled: expected counterexample (Faithful)"
done

run Performance Performance
for guard in membership consent folder project revision instrument targets \
             musician preview proof revisit snapshot verification order sides \
             format mapping allowWarnings; do
    case "$guard" in
        membership|consent) expected=Linked ;;
        folder|project|revision|instrument|targets) expected=Scoped ;;
        musician|preview|proof) expected=Approved ;;
        revisit|snapshot|verification) expected=Verified ;;
        order|sides|format|mapping) expected=Faithful ;;
        allowWarnings) expected=Available ;;
    esac
    sed "s/Omit = \"none\"/Omit = \"$guard\"/" Performance.cfg >"$guard.cfg"
    if run "$guard" Performance >"$guard.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$guard.log"; then
        cat "$guard.log"
        exit 1
    fi
    echo "Performance $guard disabled: expected counterexample ($expected)"
done

run Sharing Sharing
for guard in client return token project source decision stop reply; do
    expected=Safety
    case "$guard" in
        client) reason="old client" ;;
        return) reason="stale result" ;;
        token) reason="wrong reply" ;;
        stop) reason="wrong stop" ;;
        reply) expected=Usable ;;
        *) reason=$guard ;;
    esac
    name=Sharing_$guard
    sed "s/Omit = \"none\"/Omit = \"$guard\"/" Sharing.cfg >"$name.cfg"
    if run "$name" Sharing >"$name.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$name.log"; then
        cat "$name.log"
        exit 1
    fi
    if [[ "$expected" = Safety ]]; then grep -Fq "bad = \"$reason\"" "$name.log"; fi
    echo "Sharing $guard disabled: expected counterexample ($expected)"
done

run Launch Launch
for guard in agent runtime folder recheck; do
    expected=Authorized
    if [[ "$guard" == recheck ]]; then expected=Current; fi
    name=Launch_$guard
    sed "s/Omit = \"none\"/Omit = \"$guard\"/" Launch.cfg >"$name.cfg"
    if run "$name" Launch >"$name.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$name.log"; then
        cat "$name.log"
        exit 1
    fi
    echo "Launch $guard disabled: expected counterexample ($expected)"
done

run Conversation Conversation
for guard in picker scope stop client binding playback editing authority; do
    case "$guard" in
        picker|scope|stop|client) expected=Authorized ;;
        binding) expected=Fresh ;;
        playback) expected=Uninterrupted ;;
        editing) expected=Focus ;;
        authority) expected=Musician ;;
    esac
    name=Conversation_$guard
    sed "s/Omit = \"none\"/Omit = \"$guard\"/" Conversation.cfg >"$name.cfg"
    if run "$name" Conversation >"$name.log" 2>&1 || ! grep -Fq "Invariant $expected is violated" "$name.log"; then
        cat "$name.log"
        exit 1
    fi
    echo "Conversation $guard disabled: expected counterexample ($expected)"
done
run Update Update
for guard in Consent Version Signature Backup Ready; do
    name=Update_$guard
    sed "s/Omit = \"none\"/Omit = \"$guard\"/" Update.cfg >"$name.cfg"
    if run "$name" Update >"$name.log" 2>&1 || ! grep -Fq "Invariant $guard is violated" "$name.log"; then
        cat "$name.log"
        exit 1
    fi
    echo "Update $guard disabled: expected counterexample"
done

for model in LaunchFrame AnalysisPacks SetupTempo TimingPlan AppLifecycle EngineSupervisor IPC Persistence Migration; do
    run "$model" "$model"
    for guard in $(awk '/^INVARIANTS / {for(i=2; i<=NF; i++) print $i}' "$model.cfg"); do
        name=${model}_$guard
        sed "s/Omit = \"none\"/Omit = \"$guard\"/" "$model.cfg" >"$name.cfg"
        if run "$name" "$model" >"$name.log" 2>&1 || ! grep -Fq "Invariant $guard is violated" "$name.log"; then
            cat "$name.log"
            exit 1
        fi
        echo "$model $guard disabled: expected counterexample"
    done
done
