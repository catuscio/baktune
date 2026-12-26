# Desktop decision protocol

Run `make check-tla` at the repository root. Use a local JDK and set
`TLA2TOOLS_JAR` to the path of your trusted tla2tools.jar. The runner also
recognizes the mise installation of http-tla2tools 1.7.4 and a mise JDK.
No Java dependency is included in the app. On a Mac with the desktop build
prerequisites installed, `make check-p0` also runs Python tests, the native
WebKit scenario and Rust tests.

[Launch.tla](Launch.tla) covers the [single Tauri host](../desktop/src-tauri/src/setup.rs)
and the [agent handshake](../scripts/agent_player.py). Reconnecting to the
same song after trying the example creates a new runtime. Opening the player
requires the agent launch mode, that runtime and its selected scope. The
launcher checks again under the setup lock before marking the player ready.
TLC explored 15 distinct states. Four negative controls independently remove
the mode, runtime, scope and readiness checks. This models cooperating
processes and atomic activation. It does not authenticate the operating
system user or model macOS dialogs.

[Conversation.tla](Conversation.tla) covers the picker, one active connection,
automatic project links, revocation, stale suggestions, playback, editing
and musician authority. TLC explored 104 distinct states. Eight independent
controls omit the picker, folder match, stop, client, binding, playback,
editing and authority checks in turn. Each
must violate the matching invariant. This covers the transition rules only.
Native dialogs, third-party clients and real scheduling need separate tests.

[Review.tla](Review.tla) describes two sections, four possible selections
per section (including pending), independent revisit flags, one writer,
one render and delayed requests from any prior revision. [Review.cfg](Review.cfg)
bounds successful saves at four. The initial state is empty. The example
can select C, select A, render, mark the first section for review and
attempt publication. Checking again at publication must reject that render.

| Model step | Implementation boundary |
| --- | --- |
| Stage, Commit | Rust review::save holds write.lock, compares the revision and history, syncs a temporary snapshot and renames it. |
| Discard | An interrupted uncommitted save leaves the visible snapshot unchanged. Orphan cleanup is outside the model. |
| Render | Python delivery.selection rejects missing, flagged and invalid choices. Valid immutable example hashes are assumed here and tested in Python. |
| Finish | Python delivery.build checks snapshot bytes under the same advisory lock before moving files. A revision change rejects the old render even if the user switches back. |
| Stutter | Audition, read-only AI queries and reopening do not write a selection. |

The safety monitor records a violation on the transition where it occurs.
Four negative controls disable one guard per run. The runner requires the
matching counterexample for each guard. Syntax errors, missing tools or
a different invariant failure cannot count as a successful negative control.

This bounded safety check assumes cooperating writers, atomic snapshot rename
and stable sources. It does not establish liveness, hash correctness, audio
quality, crash atomicity of a multi-file delivery or equivalence to all
implementation paths. A standalone JSON file edited externally does not
share the desktop lock.

When changing persistence, cancellation, cache ownership or delivery, update
the model or add a smaller model for the new protocol. Keep a counterexample
test and a corresponding implementation regression test for each new guard.

## Comparison drafts

[Draft.tla](Draft.tla) models two windows sharing one local comparison
draft. The project lock serializes a save or discard with rendering. A
writer checks both the project revision and the last observed draft token.
A successful manual render may remove its own unchanged rows. Failed
renders, fresh proposals and mismatches leave those rows intact.
TLC explored 261 states with up to three writes and two project advances.
Three negative controls exercise each check. The model assumes atomic file
replacement and unique tokens. Python tests cover the stored bytes and
approval isolation. Native tests cover number entry and normal window close.

## Project analysis

Projects.tla models one cache key with two callers. The lock serializes the
lookup, digest check and analysis. A waiting caller can leave independently.
A cancelled owner or crashed worker drops pending work, then the next caller
can retry. Source change represents a mismatch at final revalidation.
Publication is one transition at the last cancellation checkpoint. A cancel
request arriving after it need not unpublish a result. Corruption and eviction
between uses must force a miss. This does not model maliciously forged hashes,
process scheduling or changes between the last check and physical rename.

The same runner checks 102 distinct states and requires three independent
counterexamples for bypassing digest, cancellation and source checks.
See scripts/test_projects.py and scripts/test_song_review.py for filesystem
and worker tests. The Review model separately covers stale delivery decisions.

[Release.tla](Release.tla) models one previously verified export and one
new export in song_review._export and _resume. A process can stop before
or after moving the audit directory. The final rename runs under the same
lock as the audit move. Recovery must check both the delivered files and
the exact approval snapshot, and leave the previous export intact.
Three negative controls remove these requirements independently. This
finite model assumes atomic renames and abstracts file validation as a
boolean. It does not simulate hardware failure or clean up orphaned files.

Relay models one device with two pairing epochs, an owner and a second account.
TLC checks account isolation, rejection of stale work after reconnecting, and
at-most-once dispatch per request. Three negative controls remove these guards
individually. Cryptography, network availability and client retries with new
request IDs are outside this finite model.

## Export authorization

[Authorization.tla](Authorization.tla) specifies a safety contract for one
proposal and a two-file delivery. Only the musician may approve. Source and
edit map changes independently invalidate the proposal for publication.
The mandatory checks yield a single verdict for the staged bundle. A failed
or unknown verdict blocks publication, as does replacing the bundle after
validation. Cancellation before publication must leave zero new files
visible. Publication makes both files visible in one terminal step.

Seven negative controls exercise approval, input freshness, each nonpassing
verdict, bundle identity, cancellation and partial visibility. This model
assumes reliable change detection and an atomic final check and publish.
It does not verify file hashes, authenticate the caller or establish that
an implementation meets the contract. Review covers decision revisions
and Release covers recovery of earlier deliveries.

## Agent development evidence

[Evidence.tla](Evidence.tla) models one evaluation with two submitted
conditions and a terminal decision. Promotion requires both sides, safe
execution, no protected regression, a benefit, independent held-out
support and unchanged evidence. Fixed-observation trials must also preserve
the blind, verify eligible renders and attribute the gain to the intervention.
Disabling any one of nine guards must
produce a counterexample. A developer's local finding does not grant
promotion or musician approval.

The model abstracts the statistical test and checks one decision at a
time. It cannot verify a trust boundary, recording independence or the
scorer. [Python cases](../tools/test_agent_gate.py) exercise counting,
weighting, stale files, CLI status and sign probabilities separately.
The [decision tests](../tools/test_decision_score.py) cover the rubric and
the [audio tests](../tools/test_decision_audio.py) inject faults into linked
channels. The model treats their results as inputs.

[Inspection.tla](Inspection.tla) checks two successive trials with a hit
and a reference. A comparison can earn credit only if this trial returned
both measurements and its receipt still matches. Four negative controls
allow a stale session, one missing endpoint, a failed call or a changed
receipt. The [inspection tests](../tools/test_decision_inspect.py) replay
the actual pages and exercise movement and evidence IDs.

## Repeated source audio

[Reuse.tla](Reuse.tla) compares the sorted interval scan with an independent
count of copies of a changing pair of adjacent source frames. It enumerates
three half-open spans over five frames in every order, including empty and
nested spans. A single change witnesses reuse. An additional case represents
constant audio. Removing sorting, retaining only the last end, or ignoring
whether the samples change must each produce a counterexample.

The model starts after the fades have been excluded. The
[Python tests](../scripts/test_join_review.py) derive the spans from actual
edit maps and independently count adjacent source IDs. Neither check can
determine whether the repetition is audible.

## Recording layout

[Layout.tla](Layout.tla) expands three recording IDs in any order, each mono
or stereo, with repeated or unknown roles and any nonempty selection. An
independent count of preceding selected channels determines the expected
column for every side. All 2,688 cases also run against the Python
[track mapping](../scripts/test_track_layout.py). Including unchecked
recordings, merging by role or dropping a stereo side must yield a
counterexample. This checks the chosen mapping. Only the musician can tell
which microphones captured the same performance.

## One performance per project

[Performance.tla](Performance.tla) checks the same project lifecycle for
drums, guitar and bass. A musician selects one or both simultaneous captures
in either order. An independent double and a timing reference remain outside
the edit. Sharing requires a matching folder, project ID, revision,
instrument and ordered target list.

Mandatory checks must pass before approval and publication. An advisory
warning or inconclusive listening check leaves both the original and the edit
available to the musician. Neither the agent nor a check may approve. A revisit
flag or a changed decision, source, preview, dry signal or edit map blocks
publication. The export must retain file order, mono PCM24 and stereo float32
formats, and the chosen map on every channel.

TLC explores 1,011 distinct states. Eighteen negative controls include a
wrong folder, a substituted instrument, a changed encoding and a policy
that wrongly blocks a healthy choice with a listening warning. The model
uses symbolic hashes and maps for one passage. It assumes accurate grouping
by the musician. It cannot establish audibility, validate real samples or
prove the implementation conforms. See the [project](../scripts/test_instrument_projects.py),
[delivery](../scripts/test_performance_delivery.py) and [player](../desktop/session.test.mjs)
tests for concrete cases.

## Reconnecting and changing projects

[Sharing.tla](Sharing.tla) explores 171 distinct states with two shares,
one pending call and three connections. The first and third connections
point to the same folder. The previous client must stay expired, even if a
call finishes after the folder changes back. A change to the project,
source or decision invalidates a proposal. A delayed stop cannot remove a
newer share. A valid client can still start a call, respond or stop sharing.

Eight negative controls remove one check at a time or disable valid replies.
These are bounded interleavings with symbolic file identities. They assume
unique tokens and do not model the filesystem. The [client](../scripts/test_local_agent.py)
and [snapshot](../scripts/test_instrument_projects.py) tests replace real
files in temporary directories.

### Preview updates

`Update.tla` models one consent decision, a signed archive with a matching build, atomic exchange, startup readiness, connection commit and recovery. TLC checks six invariants and eventual termination under weak fairness. Five negative controls remove one guard each. A forced interruption can leave a verified new bundle with the old runtime and a hidden backup. This is a terminal state requiring manual inspection. The model assumes atomic filesystem exchange, transactional setup and eventual return of external tools. It does not model concurrent external writes or prove cryptographic correctness.

## Preview 11 recovery models

- AppLifecycle covers host ownership, session routing, readiness and protecting an active editor. It also checks that update handoff stays within one installation, no player starts during exchange and a feedback draft cannot change the installation. The replacement and the retiring process count as one logical host during exchange.
- EngineSupervisor covers startup, failure, replay limits and cleanup after a forced host exit. It assumes the worker receives a parent-exit notification and can stop its private process group. The negative control stops only the engine and strands an analyzer.
- IPC covers message sequencing and request matching.
- Persistence covers recovery of published project state.
- Migration covers local pairing, profile retention and folder scope.

Run the same check-tla target for these models and their negative controls.
The bounded models describe protocol rules. Native package tests exercise
the actual filesystem, process termination and socket behavior.

## Preview 12 launch messages

[LaunchFrame.tla](LaunchFrame.tla) checks a single native launch request.
Two units represent the 64 KiB body limit. The receiving process authenticates
the peer before accepting a size, then waits for exactly that much JSON.
Once a complete, valid message is available the receiver can dispatch it
even when the sender is still waiting for a reply. Five negative controls
exercise these guards, including the previous dependence on end of stream.
This checks whether the next step is enabled. It makes no claim about OS
scheduling or how quickly a window opens. The Rust socket tests and
the disposable macOS owner check exercise the actual transport.

## Tempo in the import form

[SetupTempo](SetupTempo.tla) tracks the origin of an automatic BPM across
two beat modes, two offers, a retry, an open form and a pending project copy.
With one fixed folder it reaches 166 states. Seven negative controls cover
an indecisive offer, an old suggestion after a retry, display or staging
of a stale value, replacing a manually chosen tempo during regrouping,
and publication after replacement or a mode change.
Confirmation or manual entry makes the number the musician's choice.
The native probe covers the downbeat and individual meter rows separately.
The model assumes an atomic final check. [Setup](../scripts/session_setup.py),
[project creation](../scripts/projects.py) and [import](../scripts/legacy_import.py)
repeat identity checks at their boundaries. The model does not prove
filesystem atomicity across processes or evaluate musical correctness.

## Timing proposals

[TimingPlan.tla](TimingPlan.tla) abstracts four attacks, two linked channels,
one ornamental pair, an unsafe handle and two optional reference events.
It places a protected local attack at sample 8 and an attack known only to
the whole-song screen at sample 1, then varies the extent of the shifted
source interval. The 1,002 reachable states preserve shared
shifts, strict order, the pair's internal spacing, safe handles and one-to-one
ordered references. A move cannot displace a tied or exact reference pair
or include either protected attack. A referenced move must reduce the
distance to the reference plus its modeled pocket offset. Each of nine
disabled guards has a counterexample. This finite abstraction checks constraints.
It does not establish detector accuracy or equivalence to the
Python implementation. See the exhaustive small-input checks in
`scripts/test_timing_plan.py` and the independent waveform verifier.

AnalysisPacks checks explicit consent by purpose. Guitar and bass use the same
file with independent choices. The beat mode can be Small, Full or an explicitly
selected ensemble requiring both files. Removing a file disables every mode
that needs it. Invalidation keeps the preference but prevents dispatch.
Replacing a damaged file requires fresh consent for all affected modes.
Experimental Drum Bleed is import-only. Uninstall retains the files and revokes
consent until a new enable action. TLC explored 5,424 states and detected all
seven single-guard mutations, including implicit bass activation on guitar consent.
The model abstracts verified bytes as set membership and checks one atomic
dispatch. File I/O and cancellation of running jobs are outside its scope.

분석 팩 모델에서 기타와 베이스는 같은 파일을 쓰더라도 각각 동의해야 한다.
박자 모드는 Small, Full, 두 파일이 모두 필요한 앙상블 중 하나만 선택한다.
파일을 지우면 관련 모드가 모두 꺼진다. 파일이 손상되면 설정은 유지하고
실행은 차단한다. 손상된 파일을 교체하면 관련 모드를 다시 켜야 한다.
실험용 Drum Bleed는 가져오기만 허용한다. 앱을 제거하면
팩 파일을 남겨도 사용자가 다시 켜기 전까지 모델을 실행하지 않는다.
TLC에서 서로 다른 상태 5,424개를 확인했다. 기타 동의로 베이스까지 켜는 경우를
포함해 보호 조건을 하나씩 끈 일곱 경우 모두 반례를 찾았다. 파일 검증 여부와
한 번의 실행 요청을 추상화했다. 실제 입출력과 실행 중 작업 취소는 범위 밖이다.
