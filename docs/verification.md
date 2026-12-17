# Evidence and release checks

[Mac guide](free-preview.md) · [Architecture](architecture.md) · [Test commands](developer.md#development)

## Preview 6 on Mac

December 18, 2026 · Apple silicon, macOS 27.2.1 · Tauri 2.13.1 · application through `4cccf27`. All client fixtures used temporary profiles and generated audio. [Mac instructions](free-preview.md) · [한국어 설치](free-preview.ko.md) · [Native captures](../screenshots/README.md)

| Check | Result |
| --- | --- |
| First launch | Korean and English, both themes, missing apps, copy fallback, keyboard navigation and settings passed the WebKit probes. Verified each installed bundle ID and URL scheme. The probe simulated the external app launch, clipboard and native selection. |
| Live review | Four runs covered drums in both languages, guitar in English and bass in Korean. The local MCP handler and native player exchanged setup, consent, analysis, passage and proposal data. Checked the inspected waveform, a deferred proposal during playback, automatic follow when idle, B and C moves and zero automatic approvals. Reviewed 54 captures. |
| Delivery | All three instruments produced approved ZIPs. Session choices survived restart. The upgrade fixture recovered older decisions and reproduced four WAVs byte for byte. |
| Packaging | A Mac build rejected an unpaired launch and recovered from an offline setup failure. The install test checked per-client registration, unselected access denial, example launch through stdio, disconnection, runtime reuse and replacement, migration of one of three prior profiles, update and removal. The existing song and review survived. |
| Installed clients | Claude Code reported a connected stdio server for both modes. The Codex app server ran local tools for three instruments, then selected the example and disconnected after migration. No model turn or account credentials were used. |
| Regression | 74 tool tests, 256 script tests and 23 player tests. The isolated format run covered the three optional player cases. Rust passed 15 tests in each of the release and probe builds. Ruff, ty, Clippy and formatting passed. |
| [TLA+](../formal/README.md) | All 13 bounded models passed. All 76 negative controls produced the expected counterexamples. Conversation explored 124 distinct states and exercised seven controls. |

The same five-minute, 16-channel synthetic project ran once per build on this Mac. This is a local timing check. It does not measure musical preferences or model accuracy.

| Build | First analysis | Cached | 100 two-second edits | Peak worker RSS |
| --- | ---: | ---: | ---: | ---: |
| Preview 5 | 4.238 s | 2.9 ms | 10.099 s | 225.2 MiB |
| Preview 6 | 4.251 s | 2.9 ms | 10.108 s | 226.5 MiB |

The packaged app has an ad hoc signature and no Apple notarization. Account-specific prompt insertion and tool availability in ChatGPT and Claude Desktop, manual system dialogs, browser sessions, Windows and independent musician testing remain unverified in this run. See the documented link formats for [ChatGPT](https://learn.chatgpt.com/docs/app/commands#deep-links) and [Claude](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link).

## Preview 5 on Mac

December 18, 2026. Apple silicon, macOS 27.2.1, app code at `6c8a407`.
Both views use Tauri 2.13.1. The tests used temporary profiles and generated audio.

| Check | Result |
| --- | --- |
| Setup and player | The Korean and English setup probes tested an empty folder, retry, the WAV count, request copy UI and management. The probe used a simulated clipboard and folder picker. The player restored choices after restart and verified exports for all three instruments. |
| Installation | The packaged app rejected an unpaired player launch. After an offline failure the installer retried, set up three temporary client profiles, launched the example and a recording folder through MCP, updated and uninstalled. The song and saved review survived. |
| Clients | Claude Code stdio and the Codex app server worked locally. No live Claude Desktop account, web chat or paid model call was used. |
| Regression | 72 tool tests, 251 script tests and 23 player tests. Three optional player cases ran in the separate format suite. All 14 Rust tests and Clippy passed. The older project fixture recovered decisions and reproduced four WAVs. |
| [TLA+](../formal/README.md) | All 12 bounded models passed. All 69 negative controls produced the expected counterexamples, including four checks of the new launch sequence. |
| [Project benchmark](../desktop/benchmark.py) | One run with 16 generated tracks and 100 preparations took 11.021 s for the edit loop, with 239,173,632 bytes peak process RSS. The analysis took 4.695 s cold and 0.003 s cached. |

The release is an ad hoc signed preview without Apple notarization. These
tests do not establish installation on an unfamiliar Mac, native Windows
support, an account connection for every client or musical preference.

<a id="placement"></a>

## Drums, guitar and bass in one workflow

December 18, 2026. Runtime through `de32385` on Apple silicon,
macOS 27.2.1, Python 3.12.13, NumPy 2.5.5 and SciPy 1.18.1. [Preview 4](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.4)
uses the earlier workflow. All examples below use generated signals.

### Does moving the fades protect the notes?

For a measured note the [renderer](../scripts/prepare.py) compares a fixed
pair of fades with a [search inside the same edit](../scripts/adaptive_joins.py).
Both versions use the same recordings, requested displacement and phase-linked
map across channels. The search may keep the original placement. The selected
map is saved before listening and reused for delivery. Existing explicit maps
and grid-only moves keep their joins.

The test supplied known attacks to separate placement from detection.
For every attack, the source interval from 2 ms before to 12 ms after had to
appear intact, once and outside the fades. The requested note had to arrive
at its destination. Every other attack had to stay in place. A case fails this
measure if any interval is affected. A second screen compared energy on the
two source arms with the result over 12 and 36 ms at each join. A drop of at
least 4.5 dB on any channel with reference above −60 dBFS counted once per case.
These are engineering screens. A musician may prefer the movement of two
nearby attacks together.

We froze the generator, input hashes, baseline and scoring code before the
final comparison. The three instruments each used 56 synthetic layouts with
separately seeded audio, one to eight channels, 22.05–96 kHz, eight meters
and shifts from −96 to +95.75 ms. Waveforms included transients, ringing
strings, reflections, noise and polarity differences. Each cell shows
**fixed → selected** cases. Lower is better.

| Instrument | Affected attack window | Large energy drop | Listen again | Inconclusive |
| --- | ---: | ---: | ---: | ---: |
| Drums | 39 → 18 | 23 → 10 | 52 → 32 | 1 → 1 |
| Guitar | 38 → 17 | 18 → 8 | 51 → 32 | 2 → 2 |
| Bass | 39 → 19 | 36 → 15 | 52 → 40 | 2 → 2 |
| Total · 168 | 116 → 54 | 77 → 33 | 155 → 104 | 5 → 5 |

- The intended sample landed exactly once in all 168 cases. Placement
  changed in 104. The primary measure improved in 62 and worsened in none.
  Across all cases 344 → 209 individual attack windows were affected.
  No new full-scale contacts or boundary steps met the screen.
- Eleven already flagged cases gained a spacing warning. One guitar case
  lost another 0.009 dB. All 42 stress cases still required listening.
  An exact two-sided paired sign test gives *p* ≈ 4.34 × 10⁻¹⁹ on these
  synthetic pairs. Repeated layouts cannot establish generalization to songs.
- Placement took 34.88 ms median and 58.94 ms at the 95th percentile,
  excluding scanning, detection and playback. The serial and parallel
  checkers agreed on all 272 distinct fixed and selected renders and reports.
- The decision required no failures or new overloads or steps, fewer affected
  cases overall and for at least two instruments, no per-instrument increase
  in affected attacks, displaced or repeated neighbors, large drops,
  warnings or inconclusive cases, and p95 under 100 ms. A previous 90-case
  variant raised inconclusive results from 3 to 9. A second variant on
  120 different cases took 101.75 ms at p95. Neither qualified. The final
  manifest retained a reference to 120 in a descriptive field. Its frozen
  case list, generator assertion, hashes and scoring all cover 168.
- The table records `ca17bf6`. A subsequent check in `aaed305` tests the
  whole attack window against both fade arms after placement. It can add a
  listening warning without changing the samples. We kept the original
  results sealed. See [replay and boundary tests](../scripts/test_adaptive_joins.py).
  The research fixtures are separate from the public regression tests.

File integrity and listening evidence have different consequences. An
altered signal, invalid map or movement mismatch stops the operation.
Acoustic warnings and weak evidence stay visible for the musician. Scores
cannot approve a take, predict preference or establish an advantage over
an unassisted model.

### Local setup and client checks

- `make check check-formats check-benchmark` passed Ruff, ty, the lock
  and export checks, 72 tool tests, 251 script tests and 23 player tests.
  Three player cases need the optional formats environment. The 41 benchmark
  cases are included in the tool suite. The six desktop state tests and
  two Rust release tests passed.
- A [three-instrument test](../scripts/test_adaptive_joins.py) places an
  incoming fade arm 9 ms after a known attack and the other arm 19 ms after
  it. The attack warning survives the player, reopening and a simulated
  selection in the receipt. [Upgrade checks](../tools/check-upgrade.sh)
  restored pre-Astryx approvals and history and reproduced four WAVs byte
  for byte.
- [The Mac probe](../desktop/check-mac.sh) used an isolated profile in
  WKWebView. It exercised Korean and English, failed writes, restart after
  a forced exit, song notes, a changed selection, previous-project access,
  A/B listening, simulated approvals and verified WAV and ZIP delivery for
  all three instruments. Steady stereo monitor RMS error stayed under
  0.000011 per side outside switches. The release build still warns about
  the 638 kB main JS chunk, about 210 kB compressed.
- [The client probe](../tools/check-client-local.py) reached Claude Code
  over stdio. The Codex app server called the tools directly, including
  analysis, proposals and previews for each instrument. No model turn,
  paid API, live Claude Desktop account or hosted chat was used.
- [TLC](../formal/README.md) checked eleven bounded models and 65 deliberate
  faults. Performance and Sharing explored 1,011 and 171 distinct states.
  Symbolic file identities do not prove acoustic properties.
- Five paired local runs after one warm-up compared managed Codex skill
  setup with `10d102e`. The managed skills directory went from 4 skills,
  652 files and 5,862,410 bytes to 1 skill, 6 files and 31,105 bytes.
  Median configuration time was 150.53 → 3.96 ms. This excludes the app,
  runtime, network and client startup. The test used disposable profiles.
- We compared the optional MCP `workflow` text against `629a1ee` under
  Korean and English locale tags. Default and band responses were identical
  (806 tokens). Explicit instrument requests kept the full shared guidance
  and the chosen section, yielding 590 tokens for drums, 596 for guitar and
  578 for bass. Counts use local tiktoken 0.14.0 with `o200k_base`. The
  predeclared threshold was at least 20% fewer tokens per named request.
  Protocol costs, conversation length and answer quality were not measured.

The sections below retain earlier results and the tool names of their builds.

## Recording layouts and listening checks

December 18, 2026. Local source through `3de9feb`, Apple silicon, macOS 27.2.1,
Python 3.12.13. [Preview 4](https://github.com/catuscio/baktune/releases/tag/v0.1.0-preview.4) predates these changes. No
musician approvals, model defaults or released packages changed.

Ten synthetic layouts ran twice with different filenames, folders and
selection orders. There were 1–37 files and up to 39 physical channels.
The fixtures included unknown roles, repeated kicks, ambient-only takes,
mixed stereo and mono inputs and independent backing parts. Roles and
membership were **explicit**. These tests measure preservation after mapping.

| End-to-end requirement | `b7ecf5d` | `3de9feb` |
| --- | ---: | ---: |
| Retain the selected recordings in the analysis input | 4/20 | 20/20 |
| Export the correct files and match the independent PCM24 calculation | 8/20 | 20/20 |
| Complete the dry report | 0/20 | 20/20 |

The earlier path rejected 12 layouts before rendering. The other eight
needed additional measurement groups. A completed report can still request
listening. All paired exports matched after accounting for file order.
Twelve earlier mono cases retained the same fade rankings and PCM hashes.
See [layout tests](../scripts/test_track_layout.py) and [measurement rules](../references/fill-review.md#choose-channels-and-bands).

On synthetic guitar and bass takes, the stdio client measured a target,
13 linked files and 25 separate backing parts. Desktop worker and CLI
exports of the 14 linked recordings matched byte for byte. Duplicate paths
including hard links were rejected across roles. The compiled web UI with
a simulated bridge preserved 37 selections in order, disabled three backing
tracks and reset a removed reference to grid in both languages.

### The first hi-hat after a fill

A synthetic 120 BPM, 4/4 test used eight 48 kHz WAVs. The drum group was
kick, hi-hat, snare, stereo overheads and room. Lead guitar, rhythm guitar
and bass stayed independent. The first two sixteenth-note slots of bar 2
had no hi-hat. The second kick and the first hi-hat shared the third slot.

1. A local stdio client called `inventory`, checked the IDs and ran
   `screen_drums`. In bar 2, `drum_hits` measured the kick and hat at
   +12 and +22 ms relative to the lead guitar.
2. After sharing a disposable project, the test read `current_project` and
   sent `propose_sections` a 12 ms advance at bar 2, beat 1.5. The worker
   prepared A (original), B (12 ms earlier) and C (6 ms earlier). Export
   failed before a choice was recorded.
3. The test simulated a B approval locally. Two 25 ms linear crossfades
   moved the group by −576 samples and returned it to zero delay. The
   output peaks shifted from 2,262 and 2,272 ms to 2,250 and 2,260 ms.
   The 10 ms spacing survived. Five WAVs with six channels and the ZIP
   verified against the edit map. The eight source hashes stayed unchanged.

This tests the handoff and sample positions. The musician still chooses
the reference, the linked tracks and the version to keep.

### What the checks caught

- [Source reuse](../scripts/test_join_review.py) without a detected attack
  went from 0/96 to 96/96 detections with 0/224 false alerts on synthetic
  controls. Two adjacent changing source frames must recur outside fades.
  A warning invites listening.
- [Decay checks](../scripts/test_decay_context.py) mapped the source arms
  before smoothing. A nearby untouched burst triggered 288/288 false low-band
  alerts with the old calculation and 0/288 with mapped energy. A simulated
  high-band counterpart showed the same pattern. The new calculation flagged
  24/24 cancellation controls, cleared 24/24 aligned examples and marked 24
  silent windows weak.
- [Pair measurements](../scripts/test_phase_windows.py) reproduced an
  earlier 196-join table within 0.001 dB. On 199 joins of the same development
  recording, 33,385 pair, band and window combinations were measurable and
  47 were weak. None crossed the 3 dB loss threshold at 60 or 100 ms.
  Individual-channel decay still warranted **review**. There were 72 short
  warnings at 68 joins. At 24 ms, eight still crossed the threshold when
  centered on the original warning. Searching for the lowest value again
  within each fade found 12, which we used for the sensitivity check below.
  Neither method found any at 40, 60 or 100 ms among those 72 cases.
  Simulated sums cannot establish compatibility with the actual DAW mix.

Two experimental searches revisited the same 22 unresolved move maps in
the [inspection study](#inspecting-a-passage-on-demand). Neither met the
five additional clear cases required. Both initially cleared five. Further
attack, decay and simulated monitoring tests left **three** from 9,840
trials in 9.4 s and **two** from 34,302 trials in 26.0 s. The second search
had seen an earlier validation test. No automatic repair was adopted.
A separate sensitivity check at the 12 persistent joins retained three
technical candidates for listening. No audio was published from the search.

### Cost and regression checks

Two local process runs per version on that dry report averaged 13.60 s
and 740 MiB peak RSS at `b7ecf5d`, then 10.72 s and 159 MiB after streaming
the attack detector at `72b2a61`. A final run took 11.87 s and 162 MiB.
The report matched after excluding the new channel-count and band metadata.
These are observations on one machine and one song.

- `make check` ran 277 tests with three optional skips. `make check-formats`
  passed all 23 player tests. `make check-benchmark` passed 41 tests that
  overlap the main suite.
- `make check-tla` passed nine bounded models and 39 expected counterexamples.
  The two new [models](../formal/README.md) covered 46,305 reuse states and
  2,688 layout states. They check index and ownership logic. Signal checks
  run separately.
- `desktop/check-mac.sh` and the Rust release test passed on a disposable
  build. The native WebView restored decisions across restarts, tested
  playback, guitar and bass exports, drum verification and a blocked delivery.
  Maximum steady stereo RMS error was 0.00001084 per side on the synthetic
  monitor, excluding switches. The production frontend build passed with
  a Vite warning about the size of its main JavaScript chunk.

## Response size and round trips

December 18, 2026. Source `3de9feb`. With synthetic WAVs and an actual
local stdio MCP client, we read every row in four alternating trials.
Sizes use compactly serialized UTF-8 structured responses. They exclude
request bodies, protocol overhead and model usage.

| Query | Whole response | Compact pages | Larger page |
| --- | ---: | ---: | ---: |
| One file | 100 B | 124 B | 124 B |
| 129 files | 11,364 B | 5,923 B in 5 calls | 5,608 B in 2 calls |
| One guitar note | 340 B | 354 B | — |
| 64 guitar notes | 7,102 B | 3,132 B in 3 calls | — |
| 64 bass notes | 7,082 B | 3,126 B in 3 calls | — |
| 64 drum hits | — | 4,788 B in 3 calls | 4,456 B in 1 call |

The default pages were 32 files or 24 events. Larger pages requested 128.
The inventory rows preserved order, names and formats. Hit pages matched
exactly. String pages agreed on sample positions, reference differences
and gaps. Full mode includes ranking while compact mode adds other estimates.
For local questions a single page may suffice.

### Which calculations to keep optional

We replayed 314 recorded calls from the study below with the original code.
In 79 interval queries the basic lookup returned all the same raw rows and
page boundaries. Derived fields raised their combined response size from
112,858 to 225,053 bytes. The separate move check used 6,456 bytes over
40 calls. In 29 of the 36 replies that used it, the submitted move matched
a tested move. Holding each reply and its queries fixed, all 159 replies
still had the same observable evidence IDs and expanded answers when we
omitted move checks and substituted basic lookups for interval queries.

This is a post-hoc test of data availability. A model could reason
differently without the additional calculations. The two helpers were
offered together in the experiment. The earlier study cannot attribute
a gain or loss to either one alone. Keep them experimental.

## Inspecting a passage on demand

December 17–18, 2026. Apple silicon, macOS 27.2.1, Python 3.12.13.
The [inspection study](developer.md#let-the-agent-choose-what-to-inspect)
used the scorer at `d261a15`. Each new session had to find its own
measurements. The baseline could query the take. The short instructions
were written for the study. No condition loaded the full drum skill.
We kept recordings, answer keys and prior approvals local. One model
at low reasoning effort ran two counterbalanced repetitions of 14
questions from one recording and six synthetic controls.

**BLOCK** for the planned comparison of C with A. Of 160 attempts, 159
returned a reply. The runner stopped on an unfamiliar wait event in A.
We preserved the interruption, handled the event and ran only the
remaining items. We replayed all available replies and 314 tool calls.
These descriptive results cover the 27 complete real question–repeat
sets. Tokens are mean uncached input plus output per reply. Times are
median turn durations excluding setup and offline verification.

| Condition | Diagnosis | Edit design | Musical reference | Tokens | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Basic lookup | 23 | 26 | 25 | 10,078 | 13.8 s |
| B · A plus instructions | 22 | 26 | 26 | 10,567 | 14.8 s |
| C · A plus interval and move checks | 23 | 26 | 26 | 11,217 | 16.6 s |
| D · Both additions | 22 | 26 | 26 | 12,298 | 16.1 s |

C gained one diagnosis, lost one and tied 25 while using 11.3% more
tokens. Neither outcome for the missing A reply could produce the
required seven percentage point gain. All four conditions passed 12/12
synthetic diagnoses. The experiment did not specify the response language.
Of 159 explanations for Korean prompts, 33 contained no Hangul. Future
studies should specify the language and register equivalent names for the
same hit before collecting replies. No default changed.

Of 111 real replies, 63 did not qualify for rendering. Of the 48 linked
renders, 31 passed and 17 raised tom low-frequency energy warnings.
None was refused. All 16 six-stroke roll proposals reduced the variation
in the five internal intervals, yet nine raised warnings. Limiting fades
to 5, 10 or 15 ms left nine of 11 separate historical reconstructions
without a feasible placement.

An exploratory search revisited only flagged joins, keeping hit locations
and shared channel moves fixed. Across this and the two earlier studies
on the same recording, it cleared eight of 30 flagged proposals among
55 distinct move maps. No accepted candidate worsened a held-out energy
measure by more than 0.5 dB. These signal checks cannot establish listening
preference or compatibility with a particular mix.

At `ecccbec`, `make check` passed 239 tests with three optional skips.
`make check-formats` passed 23/23 and `make check-benchmark` passed 41/41.
`make check-tla` checked seven bounded models and 33 expected
counterexamples. The inspection model explored 32 distinct states and
caught all four guard removals.

## Decisions after detection

December 17, 2026. Local development study on Apple silicon, macOS 27.2.1,
Python 3.12.13. The [fixed-observation protocol](developer.md#fixed-observations)
compared the same structured request with and without the drum skill text.
The model received numeric observations and explicit constraints. The owner
kept audio, approval history and scoring keys local. Tools and automatic
skill loading were off. Each study used two counterbalanced repetitions of
14 questions from one recording and six separate synthetic controls.

| Frozen scorer | Evidence | Real diagnosis | Design | Reference | All three | Control diagnosis |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `da96961` | Requested differences | 28 → 28 | 28 → 28 | 26 → 26 | 26 → 26 | 12 → 12 |
| `40fb8c9` | Agent-selected pairs | 28 → 28 | 26 → 26 | 27 → 27 | 25 → 26 | 12 → 11 |

Counts read from baseline to added text, out of 28 real or 12 control
attempts per condition. Replaying all 160 responses with the frozen sources
reproduced both reports. **HOLD** in both studies. Diagnosis needed at least
seven percentage points of improvement with no paired regressions. Baseline
diagnosis was already perfect on these structured inputs. The second study
added a median 282 uncached-plus-output tokens per real pair. Two design
losses in each arm came from choosing review when the key required keep.
Both left the audio untouched. Original scores stand. Future trials can
predeclare equivalent cues and accepted actions.

We rendered 83 eligible real proposals including repeats. All met the
linked PCM24 map checks. Of 26 distinct renders, 17 raised listening
warnings. A denser fade search with additional energy checks cleared one
of seven flagged renders unique to the second study. No production change
followed. This study cannot establish listening preference, performance on
new recordings or end-to-end plugin behavior.

Source `f10554f` passed `make check-benchmark` (31 tests) and `make check`
(229 passed, three optional skips). `make check-formats` passed all 23
player tests including those three. `make check-tla` checked six bounded
models and 29 expected counterexamples. The evidence model explored 2,049
states and caught all nine guard removals. Its scope is the decision rule.
PCM integrity is checked separately on the rendered samples.

## Agent evidence gate

December 17, 2026. Apple silicon, macOS 27.2.1, Python 3.12.13. Local source
following `9f75e80`. The [paired evidence check](developer.md#agent-evidence)
is a developer command. CI uses synthetic fixtures. No recording, account
or model access is needed to test the decision rules.

The owner-side audit checked 111 earlier responses and 80 fresh responses
from one recording. The new trials used the pre-fix engine at `04291bd`,
the same eight development questions, Codex CLI 0.177.4, one model at low
effort and read-only MCP calls. All 80 included measured hits. Each
study ran its own control. We kept invalid answers and scored them
as zero. F1 below is the mean over questions at 15 ms, on a 0–100 scale.

| Change | Pairs | Whole-loop errors | F1 | Outcome |
| --- | ---: | ---: | ---: | --- |
| Hit lookup bounds | 8 | 3 → 2 | 91.7 → 57.5 | Hold. Three invalid replies. |
| Final response schema | 8 | 3 → 4 | 91.7 → 79.2 | Hold. No gain in completed replies. |
| Add bounds within the schema condition | 8 | 4 → 2 | 79.2 → 91.7 | Local to that condition. No reduction in hit lookup errors. |
| Add role guidance to both changes | 8 | 2 → 0 | 91.7 → 90.8 | Hold. One roll regressed. |
| Role guidance alone, order reversed on repeat | 16 | 8 → 3 | 80.8 → 70.8 | Hold. Usable answers fell from 15 to 12. |

The middle three comparisons share the same 32 responses. No new agent
default qualified. Results concern this harness and recording. They do not
measure the subsequent downbeat fix, an independent recording or perceived
sound quality. Of eight overlapping historical comparisons, four lacked
complete execution traces and four remained on hold.

The real Make targets accepted the local result only in development and
rejected a stale candidate. `make check` passed 210 tests and skipped three
optional tests. All 23 player tests passed with `make check-formats`. Ruff,
ty, lockfile and export checks passed. `make check-tla` checked the five
existing models plus 257 [evidence states](../formal/README.md#agent-development-evidence).
Disabling each of 26 guards, including six for evidence, produced the
expected counterexample. Neither a pass nor a model check approves a take.

## Counting an early first attack

December 17, 2026. Mac, Apple silicon. Against `04291bd`, the mapped first
bar lost an attack just ahead of the downbeat even with 500 ms of pre-roll.
With the change, the second kick fell within 15 ms of the known synthetic
target in 36/36 cases, up from 0/36. All 24 late controls still agreed with
the fixed grid. The [test](../tools/test_onset_context.py) crosses 44.1, 48
and 96 kHz with 60, 72, 90 and 120 BPM. The earlier pickup stays outside
bar one. A cut that removes the attack still loses the first kick.

[Boundary cases](../scripts/test_tempo_review.py) cover fractional radii,
meter changes, a reference track and an event one sample too early.
[The stdio test](../scripts/test_bridge.py) queries the same audio twice
with different grid settings. In a separate private check on one recording,
agreement with three historical time estimates within 15 ms rose from
one bar to three. The internal bar stayed unchanged. This measures indexing
of already detected attacks. It says nothing about listening preference.

## Compact inventory pagination

December 17, 2026. Local source based on `15a08ae`, Apple silicon. The MCP
`inventory` description now states the page size, default and offset bounds.
The schema, validation and audio processing are unchanged.

In six paired file queries on one private recording, both descriptions led to
six correct answers. Stating the bounds raised one-call successes from one to
six and reduced total calls from eleven to six. Each condition ran once per
query with only MCP available. These exploratory results cover file lookup.
They do not establish a general improvement in musical judgment or speed.

[The stdio test](../scripts/test_bridge.py) checks the advertised limits,
reads 129 synthetic files in pages of 128 and one, checks the default and
minimum page sizes and rejects three invalid requests. `make check` passed
196 tests and skipped three optional cases. `make check-formats` passed all
23 player tests. `make check-tla` reproduced the five state counts and 20
expected counterexamples below. TLC covers the modeled workflows only.

## Local regression checks after Preview 4

December 16, 2026. Apple silicon, source through `80d5414`. Run `make check`,
`make check-formats` and `make check-tla`. The default run passed 195 tests and
skipped three optional cases. All 23 player tests passed with optional formats.
Ruff, formatting, lockfile consistency and ty passed. TLC explored 5,833 review,
102 project, 19 release, 17 relay and 81 export states. Disabling each of
20 guards individually produced its expected counterexample. Bounded models
assume reliable change detection and atomic publication. They cannot certify
audio quality or behavior on untested filesystems.

- [Publication tests](../scripts/test_publication.py) exercise grouped PCM,
  changed inputs and competing destinations. [Strings tests](../scripts/test_strings_export.py)
  check staged mutation, managed locks and destination races. Linux and Windows
  publication paths still need native verification.
- [Drum tests](../scripts/test_drum_audit.py) compare arbitrary excerpt offsets
  at 44.1, 48 and 96 kHz. Anchor analysis bins to the song. Share the same
  detection reference between renders. Preserve filter context and recheck
  the full song near excerpt boundaries. A changed detector count warrants
  listening and does not establish a new note or audible defect.
- For private evaluations, freeze source hashes and historical choices on the
  evaluator side. Give offline workers read-only excerpts, then send only
  de-identified questions and numeric observations to fresh tool-disabled
  sessions. Alternate condition order, compare identical input hashes, count
  extra timestamps alongside matches, and record cached input, output and elapsed
  time separately. Keep calibration and retests separate from held-out results.
  Never commit recordings, prompts, account data or answer keys.

A single-song exploratory run covered 23 sections, 14 diagnoses and 11 tail
comparisons. They overlap. Adding the compact drum instructions to the same
measurements showed no clear overall advantage. Weak onset candidates helped
both conditions recover missing strokes in a targeted retest. Keep these checks
available on demand. No automatic preference, model ranking or cross-song
quality claim follows from this run.

## Preview 4 checks

On Apple silicon, a Codex model using synthetic drums chose inventory, drum screening and one bar of hits. It estimated a 26 ms late snare at about 24 ms and left the recordings unchanged. Claude Code connected over stdio. The Codex client probe also staged drum, guitar and bass comparisons.

- The default Python run passed 182 cases and skipped three. All 23 player cases passed with optional formats. Four bounded TLC models and 13 negative controls ran, including archived relay checks. These models do not establish audio quality.
- The Mac WebView probe confirmed a song note, stopped sharing, restored it on reconnection and forgot it without changing approvals. The [first listen script](../tools/musician/first-listen.ko.md) still needs five independent musicians.
- The delivery verifier compared eight mono PCM24 tracks sample by sample after DAW import. File metadata differed, audio matched. See [independent guitar measurements](onset-research.ko.md). Independent bass and drum evaluation remains open.
- [Chrome for Testing probe](../research/check_browser_local.py) passed with a disposable extension and a synthetic demo. It tests native messaging only. It has no page access and ships outside the installer. Regular ChatGPT and Claude web sessions remain unverified. No hosted relay is included.

## Preview 3 development checks

December 2026, Apple silicon. The local client probe used isolated profiles.
Claude Code reported a connected server. Codex app-server read inventory,
measured drums, staged a proposal and produced A/B previews plus separate
guitar and bass A/B/C comparisons. No model turn or personal account was used.

- Python ran 180 cases across relay, tools, engine and player. Three optional
  cases skipped in the default player suite. All 23 player cases passed with
  optional formats. Ruff, ty, Rust tests, Clippy and the legacy upgrade passed.
- The Mac WebView tests covered two languages, restart, approvals and delivery.
  The player-ready indicator confirms an installed runtime, not each AI account.
- TLC explored 5,833 review, 102 project, 19 release and 17 relay states.
  Disabling each of 13 guards separately produced a counterexample.
- A synthetic 4-second, 96 kHz, 16-track stereo workload compared with
  e9ee29a reduced observed peak process memory from 265 to 137 MiB for guitar
  and 344 to 133 MiB for bass. One 18-note bass response reduced the measurement
  payload from 3,070 to 967 bytes. These are individual observations, not model
  token counts or estimates for a full song.
- [Relay tests](../relay/) used in-process HTTP, an ephemeral RSA key and a
  real local stdio server with a synthetic WAV. No public endpoint or linked
  ChatGPT or Claude web account was involved. Test live issuer authorization,
  revocation and client compatibility before any web launch.

Mac follow-up checks include a clean physical Mac, local client account tests,
independent performance annotations, real listening sessions and the five-person
onboarding trial. Windows is a separate platform investigation. Do not count development fixtures as musician feedback.

## Preview 2 evidence

Recorded on Apple silicon, macOS 27.2.1, December 2026. These results describe the [tagged build](https://github.com/catuscio/baktune/tree/v0.1.0-preview.2), not a guarantee for current development. [Original test notes](https://github.com/catuscio/baktune/blob/v0.1.0-preview.2/docs/compatibility.ko.md) include earlier runs and retries.

| Scope | Evidence | Still to verify |
| --- | --- | --- |
| Installation | Temporary home, English and Korean setup, offline failure and retry, three client profiles, example and folder launch through local MCP, blocked direct player launch, update, removal and retention | Clean Mac with no developer tools, Finder permissions and download warning |
| AI | Codex CLI tool calls with synthetic WAVs, Claude Code local connection, Claude Desktop configuration tested via SDK, separate ChatGPT example prototype | Real conversations, desktop permissions, plugin distribution and web pairing |
| Engine | 168 Python checks, Rust test, optional formats and upgrade from a pre-Astryx project with restored choices, history and four identical WAVs | External devices and long sessions |
| Formal | TLC checked 5,833 approval, 102 project and 19 recovery states. Removing ten guards separately produced counterexamples | Models cover their specified bounds. See [TLA+](../formal/README.md) |
| Distribution | Unnotarized Apple silicon preview. Earlier Intel development builds ran under Rosetta. Windows cases simulated on Mac | Native Windows and Intel installations, signing and notarization |

## Audio baseline

- Synthetic drum matrix across 44.1, 48, 96 and 22.05 kHz with 2, 8, 4 and 32 mics respectively. All 46 outputs matched independent PCM24 expectations. A private eight-channel legacy map reproduced 199 fades across 45 passages with zero difference outside fades and up to one PCM24 step inside. Preserve previous approvals with their original audio. Never transfer them to a new render.
- Two separate stereo float32 guitar performances and a mono PCM24 bass performance retained source hashes. Candidate hashes and unchanged samples outside the test passages matched. [Onset measurements](#onset-evaluation) use development data. [Research protocol](onset-research.ko.md) describes held-out evaluation.
- Fixed stereo WebKit checks compared solo, mono, click and return signals. Stable windows excluded the first 60 ms and final 20 ms between switches. Verify real cymbal and tom tails, polarity, guitar bends and bass releases in context.
- A five-minute 48 kHz synthetic 16-channel session took 4.30 s for the first analysis and 2.7 ms for cache reuse. Preparing 100 two-second edits took 2.98 s and added about 86 MiB. Peak worker RSS increased from about 202 MiB at 10 edits to 215 MiB at 100. These are observations on one setup.

## Before a release

Run on a clean checkout. Use temporary profiles and synthetic audio. The install check may download dependencies.

```sh
make check-p0
make check-formats
tools/check-upgrade.sh
uv run --locked --extra mcp python tools/check-client-local.py
uv run --locked --extra mcp python desktop/benchmark.py --projects --edits 100
out=$(tools/mac/free-preview.sh | tail -1)
tools/mac/check-connect.sh "$out/BakTune/BakTune.app"
tools/mac/check-install.sh "$out/BakTune/BakTune.app"
```

Use tools/mac/check-volume.sh on a disposable Mac volume, desktop/check-mac.sh --intel with Rosetta and tools/platform-windows.ps1 on Windows as separate platform checks. For signed releases use `tools/mac/release.sh /path/to/BakTune.app --notarize` with BAKTUNE_SIGN_ID and BAKTUNE_NOTARY_PROFILE. Keep credentials out of source. Check the published ZIP and checksum after download.

For each enabled client record the app version, mode, restrictions, successful tool call, open player, approval and verified export. Verify that rejection, stale proposals and disconnect preserve previous decisions. Separately test an unfamiliar Mac with five non-developer musicians. Give them only the repository link. The target is four independent completions through installation, first comparison, a requested change, approval and verified export. **No participants have been scored yet.**

## Onset evaluation

Development check on [IDMT-SMT-Bass Single Track](https://zenodo.org/records/7544099) and a subset of [IDMT-SMT-Guitar](https://zenodo.org/records/7544110). Recordings and annotations stay outside the repository. Follow each dataset's usage terms. Keep the bass archive as bass.zip in a private directory, with the first three Ibanez 2820 slow rock_blues 100 BPM WAVs and their matching onset TXT files alongside it. Run `uv run --locked scripts/evaluate_strings.py /path/to/directory`.

| Material | Annotated | Detected | Matched | Precision | Recall | Median absolute error of matches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bass, 17 tracks | 948 | 1041 | 776 | 74.5% | 81.9% | 10.5 ms |
| Guitar, 3 tracks | 131 | 135 | 108 | 80.0% | 82.4% | 4.6 ms |

The evaluator uses chronological one-to-one pairing within ±30 ms. The fixed 100 BPM parameter sets detector separation only. We tuned the bass window and thresholds on these recordings. This is a development measurement with no held-out validation. The 30 ms tolerance defines scoring, not a musical target. Bass release estimates were available on 303 matched notes with median absolute difference 34.8 ms. No guitar release annotations were used. Verify all markers, especially quiet attacks, legato, changes in tone and releases. There is no automatic correction based on these statistics.

## Browser checks

Use generated audio in a fresh browser tab. The test changes local decisions in a synthetic session and restores the old key in a finally block. It routes Web Audio through a silent gain node and closes the context at the end. Reload the tab after running it. Never run it on a musician's review.

```sh
uv run --locked scripts/demo.py ../qa-standard
uv run --locked scripts/demo.py ../qa-many --many
uv run --locked scripts/demo.py ../qa-final --mode final --locale ko
uv run --locked assets/player/serve_studio.py ../qa-standard/studio --port 18831
```

Run the server separately for the other two studios on ports 18832 and 18833. Use a browser runner with a Playwright-compatible page. Load [check_player.js](../tools/check_player.js) into the runner's JavaScript scope. Pass the page object to `checkPlayer`. The helper needs real pointer activation and an active tab for audio and animation frames.

```js
await page.setViewportSize({ width: 390, height: 680 })
await page.goto("http://127.0.0.1:18831/index.html?1")
console.log(await checkPlayer(page))
```

Check standard mode at 1440 and 768 px, many variants at 320 px and final mode at 390 and 1200 px. Inspect the screenshots for clipped labels, covered controls and waveform readability. Try keyboard navigation between sections, then verify that a canceled approval stays canceled after reload. Replace a preview in a throwaway build and check the stale-decision warning.

On the actual project, check the number of sections, current title, range and playing time, drawer alignment, version availability and the controls for the supplied tracks. Compare the preview PCM with the current dry mix separately. Keep actual user decisions intact.

### Regression checks

Run `make check` from the repository root to include the static CSS and playback checks. Run `checkPlayer(page)` separately in each fresh demo tab. Use another fresh tab on section 1 of the many-version demo for the resize and keyboard checks.

```js
console.log(await checkResponsive(page))
```

This test switches versions, resizes the viewport, scrolls the strip, then opens and dismisses nested dialogs. It leaves decisions unchanged. For the retry check, use a disposable server with only the demo index. Load it without section data, restore the numbered demo folder and press Retry. Apply the [review checklist](../assets/player/DESIGN.md#repeatable-interface-review) to screenshots and manual checks.
