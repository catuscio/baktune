# BakTune developer guide

[BakTune](../README.md) · [Mac installation](free-preview.md)

[Architecture](architecture.md) · [Verification and packaging](verification.md) · [Privacy](privacy.md)

## Try the demo

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use a modern browser. The project targets Python 3.12 or newer. uv can download Python and creates the local environment on first use. The demo generates its own microphones, guitar and bass. All audio stays on your machine.

```sh
git clone https://github.com/catuscio/baktune.git
cd baktune
./baktune demo ../drum-demo
./baktune serve ../drum-demo/studio
```

Open [the first section](http://127.0.0.1:18775/index.html?1). Start at a comfortable monitoring level. The server binds to loopback. Press Ctrl+C in the terminal to stop it.

1. Click **Focus · Loop** and press **Play**. Listen for the snare against the guitar.
2. Press **A**, **B** or **C**. Playback continues at the same position. Open **Hits** to compare the offsets or **Mixer** to isolate the drums.
3. Approve the version you prefer. Move to the second section with **→** and listen to the kick return. You can approve the original too.
4. Choose **Details → Export decisions** after both sections have a choice. Save the file as `../drum-demo/snapshot.json`. A Revisit flag keeps a section open.

The selected button tells you what is playing. A check tells you what is approved. Browser decisions are local to the profile, host, port and project ID. Export your decisions before changing any of those.

<details>
<summary>Build and verify a dry drum delivery</summary>


Run the commands below from the repository root. Each build needs a new directory.

```sh
uv run --locked scripts/delivery.py build ../drum-demo/plan.json ../drum-demo/snapshot.json ../drum-demo/release
uv run --locked scripts/delivery.py verify ../drum-demo/release/Drums/group.json ../drum-demo/release/Drums.zip --receipt ../drum-demo/release/receipt.json
uv run --locked scripts/final_player.py ../drum-demo/plan.json ../drum-demo/release ../drum-demo/listen
uv run --locked assets/player/serve_studio.py ../drum-demo/listen --port 18776
```

Open [the final player](http://127.0.0.1:18776/index.html?1) to check the assembled performance. The example makes four microphone WAVs. A real delivery follows the confirmed channel list.

| Output | Purpose |
| --- | --- |
| `release/Drums.zip` | Dry mono PCM24 WAVs in microphone order for the mix engineer |
| `release/Drums/group.json` | Source references and shared sample edit map |
| `release/receipt.json` | Selected versions, history and verification hashes |
| `listen/` | Final-only listening copy with backing tracks |

Keep the plan, decisions, sources, working directories and receipts together. Share the dry ZIP when that is the requested handoff. The monitoring balance, vocal fader, solo and mono controls never change the delivered microphones.

</details>

## Bring your own recordings

[Open your recordings in the Mac app](free-preview.md#setup)

[Agent tools](local-mcp.md) · [Listening checks for all three instruments](../references/listening.md) · [Earlier guitar and bass CLI](../references/strings.md) · [Research](../references/guitar-bass-research.md) · [Onset evaluation](verification.md#onset-evaluation)

Use common-origin WAV exports. The default installation reads PCM and IEEE float WAVs, including WAVEX. [Preview 6](free-preview.md#source) accepts one or more aligned mono or stereo PCM24 or float32 WAVs for any of the three instruments. Match sample rates and lengths within the performance. Backing can end earlier or later. For trusted AIFF, FLAC and other supported inputs, see [optional formats and native decoder risks](#optional-audio-formats).

| What you have | Where to start |
| --- | --- |
| A folder of unfamiliar stems | [Scan the folder and confirm roles](../assets/player/STUDIO.md#map-existing-exports) |
| Drums, guitars and bass to assess | [Analyze signed offsets and find places to listen](../references/analysis.md) |
| One performance and a reference track | [Prepare a review from WAVs](../references/preflight.md#build-a-review-from-aligned-wavs) |
| A guitar rake, bend or separate double | [Check the attack and the sustain](../references/listening.md#guitar) |
| A bass pickup or slide against the kick | [Compare the pluck and note body](../references/listening.md#bass) |
| A roll, flam or ambiguous return | [Describe the intended hits and rests](../references/performance.md) |
| A chopped tom or repeating cymbal tail | [Audit seams](../references/fill-review.md) and [compare fades](../references/gaps.md) |
| A session in Logic Pro | [Check grouping, polarity and the real mix](../references/logic.md) |
| A finished project to archive | [Plan retention without deleting files](../references/preflight.md#retention) |

### How the edits work

Every simultaneous capture of a performance follows the same delay map and crossfade boundaries. An integer sample offset moves a passage. A second transition returns to the original timeline. The renderer leaves timing outside the selected ranges intact and applies no automatic gain, EQ, polarity reversal or time stretching.

Approval binds a version to the SHA-256 of its listening WAV. A prepared multitrack session also binds the dry samples. Before assembly the tool reconstructs the preview from the selected microphones, checks both fingerprints, and rejects unresolved overlaps. After assembly it reopens the dry outputs, checks sample ownership and compares the archived bytes. [The verification guide](../references/preflight.md) explains the tolerances and limits.

A proposal with a measured attack frame can adjust the positions and widths of two shared fades. The search uses one set of boundaries across the linked channels. It compares the short and long windows, retains the signed shift and stays within the original edit range. Unmeasured moves and explicit maps keep their original boundaries. The plan freezes the chosen map before listening. [Validation and limits](verification.md#placement)

A dry-map check can catch an unintended channel move. It cannot decide whether a fill breathes, a cymbal tail sounds repeated, or a DAW compressor exaggerates a join. Listen through the transition with the band and check the current mix in mono.

### Scope and privacy

- All three instruments support tempo and meter changes at bar boundaries and a first downbeat offset. The fill auditor can use measured time slots or a stepped tempo map. Confirm one performance and its channel layout. Use 32 kHz or higher for the 15 kHz screens. The [audit guide](../references/fill-review.md) explains unavailable measurements.
- Keep some audio before the first downbeat when counting attacks. Mapped screening includes an early attack if it is at most half a subdivision before the downbeat. Each beat has four subdivisions. The report keeps the measured timestamp and signed offset. Listening and edit boundaries stay on the original map. Run `uv run --locked --extra mcp python tools/check_onset_context.py` to compare a hard cut with two views of the same synthetic recording.
- The player uses PCM16 listening copies and shared monitoring gain. Pre-mixed A/B exports support listening and decision tracking. Dry delivery requires the original recordings and their edit maps.
- The scripts never operate Logic Pro directly. Perform any DAW import, grouping and bounce checks separately.
- Generated `data.js` files contain recoverable audio. Reports and plans can contain private paths. Keep sessions outside the source tree. Only open studios built from trusted inputs.

## Use as an agent skill

Managed setup installs one [BakTune skill](../SKILL.md) for clients that support local skills. Its two short guides cover [session steps](../references/session.md) and [listening](../references/listening.md). The local [MCP tools](local-mcp.md) handle measurements and project handoff. The setup app manages the runtime separately.

For development, `python3 tools/install_skill.py baktune --location PATH` stages a self-contained copy in a fresh directory outside the checkout. The older names `baktune-drums`, `baktune-guitar` and `baktune-bass` remain available to manual CLI users. Managed setup migrates its own earlier copies and preserves user edits.

## Command line

Run `./baktune --help` in the checkout with Python 3 and uv on your PATH. The launcher resolves files relative to the caller and uses the locked project environment. To run it from any directory, link it into a directory on your PATH such as `ln -s "$PWD/baktune" ~/.local/bin/baktune`.

| Command | Purpose |
| --- | --- |
| `baktune mcp` | Run the local stdio server for an AI client |
| `baktune drums` | Screen drum timing from an analysis config |
| `baktune guitar`, `baktune bass` | Analyze or build a listening studio |
| `baktune band` | Rank passages or import annotations |
| `baktune demo`, `baktune serve` | Generate a demo or serve a local player |
| `baktune prepare`, `baktune delivery`, `baktune final` | Prepare, verify and review a drum, guitar or bass delivery |
| `baktune install-skill` | Install one self-contained skill |

Append `--help` to a command for its arguments. Existing script paths and saved review keys remain compatible.

## Development

Run `make check` for the lockfile, runtime export, Ruff, ty and the installer, engine and player test suites. The equivalent individual checks start with a locked environment.

```sh
uv sync --locked --extra mcp
uv run --locked --extra mcp ruff check . baktune
uv run --locked --extra mcp ruff format --check . baktune
uv run --locked --extra mcp ty check
uv run --locked --extra mcp python -m unittest discover -s tools
uv run --locked --extra mcp python -m unittest discover -s scripts
uv run --locked --extra mcp python -m unittest discover -s assets/player
```

Use `make audit` to look for newer versions and known advisories. Run `make update` to refresh the stable lock and test it. See [dependency maintenance](#dependency-maintenance) for optional format tests, the pip export and weekly update proposals.

The test suite generates temporary audio locally. [Browser checks](../docs/verification.md#browser-checks) exercise playback routing, layout, waveform navigation and decisions. [Design notes](../assets/player/DESIGN.md) explain the review and final modes. English is the default UI. Add `--locale ko` when generating a demo or `"locale":"ko"` in a session config for Korean controls.

### Agent evidence

Use a paired comparison when deciding whether a skill, tool or description earns
a place in the default workflow. Start with the simplest working baseline.
Change one thing. A reproducible software defect gets a regression test.
No model calls are needed for ordinary development or CI.

1. Freeze the exact candidate files, tool definitions, model, effort, task
   inputs, answer key, scorer, order and minimum useful gain. Keep the
   SHA-256 of the private `plan.json` separately **before** running trials.
2. Run both conditions from fresh sessions against identical read-only
   inputs. Alternate the first condition on each repetition. Keep rejected
   calls, invalid answers and every attempt. Compare source hashes before
   and after. Hide the key and other results from each session.
3. For detection, match each timestamp at most once within a declared
   tolerance. For [fixed observations](#fixed-observations), keep the raw
   response and replay eligible moves. Save `results.json` and independently pin
   its SHA-256. Recompute each receipt against the raw log on the owner side.
   Keep the logs, inputs, private paths and credentials outside this repository.
4. Export `EVIDENCE` (the directory with both files), `PLAN_SHA256` and
   `RESULTS_SHA256` (the two trusted digests). Run `make check-evidence`.
   For a new default, evaluate once on untouched independent recordings with
   `make check-promotion`. A pass also runs `make check` and `make check-tla`.

Run `make check-benchmark` for both versions with synthetic inputs. The
[detection fixture](../tools/test_agent_gate.py) covers version 1.

| Field in the private evidence | Meaning |
| --- | --- |
| Plan | Version 1. Set `scope`, one `primary`, a positive `min_gain`, `replicates`, hashes for `environment`, both `conditions` and candidate `files` relative to the checkout. |
| Cases | Each ID names a recording `unit`, unique prompt and input digest, positive reference count and first arm. Use `base` and `candidate`. Repeated questions use repetitions, never new recording IDs. |
| Results | One row per case, zero-based repetition and arm. Bind the condition, environment, plan, input and unique raw receipt. Include safety, usage and measurement flags, matches, responses, calls, errors, input, cached input, output and elapsed milliseconds. |

Choose `quality` in F1 points (0–100), `complete` as a fraction (0–1),
`errors` or `calls` saved per attempt, or `new_tokens` or `wall_ms` saved
as a percentage of the baseline within each recording. New tokens equal
uncached input plus output. Average within each recording, then weight
recordings equally. An invalid or unmeasured reply earns zero F1.

- **BLOCK** means missing, inconsistent or unsafe evidence. **HOLD** means
  the decision criteria failed. Check the reasons and individual regressions.
  A lost perfect or usable answer blocks adoption. On objectives other than
  F1, any paired F1 loss also blocks it. No recording may lose average F1 or
  see more tool errors. A gain must include an improving, measured, nonzero
  answer with observed candidate use on that recording.
- **LOCAL** allows a development finding only. **PASS** requires a fresh
  `heldout` set with an even number of repetitions, the planned gain and a
  [one-sided sign test](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm)
  across independent recording effects at p ≤ 0.05. Omit ties. This checks
  direction. The minimum useful effect is a separate requirement. A hundred
  excerpts of one song still yield one unit. Archive and example packets
  cannot pass.

[The gate](../tools/agent_gate.py) verifies supplied records and source hashes.
It trusts the owner to select independent units, prevent leakage, verify raw
receipts and declare every relevant file. It cannot establish those facts
from counts. Keep exploratory comparisons separate. Do not reuse a held-out
set for tuning. Neither command changes the product or approves an edit.

#### Drum techniques to test

Give the musician control of feel. Separate the agent's choice of a musical
reference from the checks that must hold for **every** proposed edit. The
table defines developer tests. Some measurements are experimental. See the
[current client tools](local-mcp.md) for what an installed client can use.

| Situation | Agent decides | Tool measures or tries | Always check | Musician chooses |
| --- | --- | --- | --- | --- |
| [Kick and hat on the downbeat](https://drumtonelab.catuscio.dev/studio/editing-the-downbeat/) | Which cue leads the phrase? Could the high sound be spill? | Compare kick attack, low end, overheads and bass. Retain nearby observations separately from the hit count. | Preserve within-kit arrival differences. Do not infer a separate stroke from a second mic. | Original, kick-led or hat-led entrance with the same backing |
| [Backbeat or shared push](../references/analysis.md) | Compare click, rhythm, bass, lead and a natural repeat. | Show signed offsets and gaps on both sides. Check tempo changes and bar origin. | Missing evidence stays unknown. Protect rests, subdivisions and independent takes. | Which note carries the pulse |
| [Roll, flam or fill](../references/fill-review.md) | Identify intended strokes, pickup and landing. Consider masking. | Compare individual mic lanes, spacing, total span and the next accent. Extend the listening window before adding a note. | Preserve order, fixed hits and simultaneous strokes. Check for missing and extra attacks. | Even roll, acceleration or the existing phrasing |
| [A grouped move](../references/review.md) | Propose one timing change and name the hits that should stay. | Find shared cuts outside attacks. Try several fade positions, lengths and curves. | Require source handles, a common sample map, unchanged gain and polarity, and a return to zero delay. | Whether the change helps in context |
| [A gap or a short decay](../references/gaps.md) | Distinguish a timing problem from a repeated or shortened tail. | Compare short and long energy windows, overheads, pairs and mono. Try a different join at the same timing. | Reject PCM mismatches and new overloads. Flag repeats, clicks and energy losses for listening. | Tom sustain and cymbal continuity |
| [DAW and delivery](../references/logic.md) | Choose timing references and the channels belonging to each performance. | Inspect groups, compare polarity with matched levels, audition the actual stereo and mono bounce. | Keep the originals and approval state. Distinguish a simulated sum from the DAW mix. Verify dry exports. | Approve, revise or keep the original |

For a timing-only request, hold gain, attack shaping and dynamics fixed.
The downbeat article's 5–15 ms crossfades are a starting range to compare.
Test the available handles and the neighboring attacks for each join. A
shift in milliseconds and a fade length in milliseconds are different
parameters. The [performance guide](../references/performance.md) covers
recording intent independently of automatic detections.

#### Where a check runs

- **Agent tools** inspect the selected files and prepare comparisons. The musician confirms which recordings capture the same take. Keep each independently played part separate, even when two files have the same role. Use [the role guide](../references/analysis.md) for repeated or unknown microphones.
- **Delivery checks** verify the approved version, source identity, timing map and exported samples. A failed verification stops publication. [The file checks](../references/preflight.md) require exact PCM outside blends. The independent PCM24 map audit allows one code of rounding inside a blend. A new delivery also has to match the approved dry hash and archive bytes. Float32 uses the original single-precision representation.
- **Listening warnings** identify joins to revisit. A repeated dry source span can trigger a warning even without a detected attack. Each performance receipt records the chosen version’s warnings. A warning never chooses a version.
- **Offline measurements** are available with `uv run --locked scripts/dry_report.py group.json rules.json --phase-windows --decay-context`. See [custom channels and bands](../references/fill-review.md#choose-channels-and-bands). Keep the actual mono fold and DAW processing in the listening check.
- **Development tests** compare methods before adoption. The earlier [decision benchmark](#fixed-observations) retains its original mono fixture, required groups and scoring rules for replay. Those fixture requirements apply only to that study.

#### Fixed observations

Use version 2 to ask what a musician should try after locating the notes.
Give both conditions the same measurements. Reserve the answer key,
alternative renders, prior messages and approval history for the evaluator.
The [synthetic controls](../tools/decision_controls.py) move just one onset,
change the level, vary microphone lag or keep the signal unchanged. Changing
only the requested reference tests whether a different plan follows from the
same PCM.

For example, the close mic in copy B peaks at 516 ms and the far mic at
520 ms. The original close peak and lead cue are at 500 ms. Both close
peaks have the same level. Ask for the change in close time, the far-to-close
lag in B and the change in level. Keep the outer two hits fixed. One answer is

```json
{"finding":"timing","basis":"isolated","evidence":[16,4,0],
 "test":"same_level_time_swap","reference":"lead",
 "action":"move","moves_ms":[0,-16,0]}
```

- Use the v1 plan envelope with `version: 2`. Each case has `unit`, `first`,
  `source` (control, history or fresh), `input` (canonical task hash),
  `task`, private `key` and `audio` (source and guards hash or null).
  For fixed observations, send only `task`. For an inspection trial, use
  the smaller view below. Shuffle options before freezing. State the requested
  claims and timing constraints in the visible question. Use the same
  vocabulary across questions when testing evidence selection.
- Keep the common run IDs, hashes and costs. Replace `valid`, `measured`,
  `hits` and `reported` with the raw `answer` string and `audit` object
  or null. [The scorer](../tools/decision_score.py) derives the outcomes.
  An invalid reply earns zero credit. Costs include failed attempts.
- Choose one primary metric. `diagnosis`, `design` and `musical` measure
  gains in percentage points. `new_tokens` and `wall_ms` measure savings
  in percent. Pair within question and repetition, then average within each
  recording and weight recordings equally. Keep synthetic and historical
  results in separate packets. Only `fresh` cases qualify for held-out use.

| Check | Rule |
| --- | --- |
| Diagnosis | Match one accepted combination of finding, certainty and discriminating test. Recompute every signed difference from the readings within its stated tolerance. Reserve `isolated` for interventions with known causes or their controlled null. Use `consistent` for a supported observation and `unresolved` for competing explanations the measurements cannot distinguish. |
| Design | Choose move, keep or review. A move supplies one signed displacement per event. Positive is later. Keep and review require an empty vector. For each bound `[i,j,lo,hi]`, equal indices constrain a shift and different indices constrain the resulting gap. Snap to samples, nearest even. Reject contradictory or unanchored plans. |
| Audio | [Dry-run](../tools/decision_audio.py) valid moves that meet the design and reference requirements. Check linked mono PCM24 files against one map. Require exact PCM outside fades, at most one code of rounding inside, one unchanged copy of each protected attack and zero terminal delay. Refuse insufficient handles. Flag clicks, repeats, band or pair losses of 6 dB and low-band tail dips of 3 dB. Level-based warnings use a reference above −65 dBFS. These are screening thresholds. Listen to flagged passages. |
| Musical intent | Require the musician's reference and preserve the declared events. Report historical direction, moved-note error and false moves separately. A deferral contributes no historical agreement. Record its coverage. |
| Efficiency | Compare cached and new tokens, calls, errors and turn time. A faster response cannot justify losing a paired success. Cost-based adoption requires joint success on every candidate attempt. |

**Testing evidence selection.** The ordered answer above measures arithmetic
when the question supplies the comparisons. To test whether the agent
selects the right measurements, set `task.pairs` to an object such as
`{"limit":8,"db":["A_db","B_db"],"tolerance":0.05}`. Ask for the relevant
comparisons in ordinary language. Keep the required pairs private. In the
answer, replace the numeric array with, for example,

```json
[
  {"left":"A","right":"B","delta":-16},
  {"left":"B_far","right":"B","delta":4},
  {"left":"B_db","right":"A_db","delta":0}
]
```

Require direct evidence for every declared relation. Order is free. Reversing
a pair reverses its sign. Check all claims including extra ones. Repetition,
unknown readings, mixed time and level units, and wrong numbers fail diagnosis.
Missing evidence earns no diagnostic credit. The design and reference checks
remain separate for a well-formed reply. Use null entries in `history_ms` for
new surrounding hits with no historical label. Keep protected indices explicit.
Use the same tolerance for all pairs in one task. Describe one musical cue
unambiguously. If two labels identify the same target, freeze both in the
private `reference` list. If listening without editing satisfies the request,
consider accepting both `keep` and `review` in `actions`. Retain the original
score when an ambiguity emerges after testing. Report any sensitivity
analysis separately and revise the next protocol before collecting more data.

#### Let the agent choose what to inspect

This developer experiment tests a question like “Is the kick ahead of the
bass here?” without pointing out the target onset. It uses a numeric table
from the incoming take. Keep the audio and answer key local. Get permission
before sharing any recording-derived observations with a model service.

1. Freeze the question, source hash, vocabulary, response format, method
   for extracting observations, costs, order and scoring rules. Use one
   recording as one study unit, even across repeated or overlapping clips.
2. Give the model the question, tempo and origin, time range, available
   lanes and common instructions. **Never serialize the whole task into
   the prompt.** The event list, guards, routes and history stay private.
3. Serve only the allowed functions from
   [decision_inspect.py](../tools/decision_inspect.py). Start with an empty
   set of visible IDs for each turn. Respect the six-call limit and fail
   closed on an unoffered function. Save every argument and the canonical
   SHA-256 digest of its result, including errors.
4. Preserve the exact reply. Recompute each result and verify the IDs,
   costs, source hash and eligibility before a local preview. Report the
   number of unrendered proposals, refusals and listening flags alongside
   successful checks. Keep interrupted turns in the ledger. A missing
   receipt blocks the planned comparison.

| Function | What the model gets |
| --- | --- |
| `measure` | Up to 48 rows, sorted by time. Select lanes, absolute `from_ms` (inclusive), `to_ms` (exclusive) and a zero-based offset. Follow `next` for another page. |
| `phrase` | The same observations with grid offsets, same-lane gaps on this page and up to 48 cross-lane differences within 35 ms. A missing neighbor may be on the next page. Proximity alone cannot identify a stroke. |
| `try_move` | Predicted gaps and a count of geometrically feasible shared fades for selected, observed hits and fixed neighbors. A null count means insufficient room. Only a rendered check can test the signal. |

Add `task.inspect` to the paired evidence format. It holds `start` and
`frames` in samples, a lane map of `[onset ID, relative strength, grid ID]`
rows, and `tails` rows of `[sample, short-window ID, long-window ID]`.
The lookup table stores absolute times in milliseconds and level differences
in dB. The owner may freeze `key.routes` with alternative sets of direct
pairs and `key.aliases` mapping another mic's ID to a shared event. Give
credit for a complete route, never a mixture of partial routes. A second
move of the same hit cannot pass. The optional `note` stays available
for human review and carries no numerical credit.

For example, a model that saw a kick at 516 ms and a grid mark at 500 ms
might return this comparison.

```json
{"finding":"late","basis":"consistent","test":"timing","reference":"click",
 "evidence":[{"left":"k2","right":"g2","delta":16}],
 "action":"move","moves":[{"id":"k2","ms":-16}]}
```

The owner stores `answer` as a serialized object with a `calls` array of
`{tool, args, result}` receipts and a `reply` string. See the
[executable example](../tools/test_decision_inspect.py). Test basic lookup,
added instructions, extra functions and both in counterbalanced order.
Report assigned conditions and actual tool use separately. Check for a
case where only the requested reference changes and one where a dedicated
mic is missing. Holding every hit is a useful baseline for the design score.

The [comparison](../tools/decision_bench.py) holds a proposal on any lost
paired outcome, overclaim, changed protected hit, event inversion, missing
exposure, incomplete candidate, extra errors or pending audio check. A
required move needs a verified render. Missing or mismatched required
receipts block evaluation. Every gaining recording needs an improved pair
with all three outcomes correct. These are conservative development rules.
The owner must verify reports against the raw traces and written audio.
Model checking covers the [decision rules](../formal/README.md#agent-development-evidence).
It cannot certify listening quality.

## Dependency maintenance

Run these commands from the repository root. Keep recordings and generated studios outside the checkout. The Python floor is 3.12. The default runtime uses NumPy and SciPy. Ruff and ty are in the dev group.

### Reproduce a session

Use `uv run --locked --no-dev` for a session. Record the Git commit, Python patch version and the digest of `uv.lock` alongside the decision snapshot. Preserve the exact tools used to approve a session until delivery is complete. A library update can change detection and rounding. If hashes change, investigate and recheck the affected windows before accepting a new render.

If uv is unavailable, create a virtual environment with Python 3.12 or newer, then run `python -m pip install --require-hashes -r requirements.txt`. This generated export includes the default runtime only. Use `python scripts/demo.py ../drum-demo` in that environment.

### Optional audio formats

The default reader handles little-endian RIFF WAV and WAVEX with PCM 8, 16, 24 or 32 bits and IEEE float 32 or 64 bits. The writer emits PCM16 previews and PCM24 dry stems. The dry delivery path validates the microphone layout separately. Re-export compressed WAV, RF64 and unsupported containers as ordinary WAV before use.

Some SoundFile wheels include [libsndfile](https://github.com/bastibe/python-soundfile#libsndfile). Check the actual native version and [open advisories](https://security-tracker.debian.org/tracker/source-package/libsndfile). A clean Python package audit cannot clear native libraries bundled in wheels. The macOS arm64 SoundFile 0.14.0 wheel tested with this project reported libsndfile 1.2.2. Keep untrusted files out of both scanning and playback.

For trusted AIFF, FLAC or other formats supported by the installed decoder, run only the commands that need it in isolated environments. Review the generated mapping between scan and pack.

```sh
uv run --isolated --locked --no-dev --extra formats python -c "import soundfile as sf; print(sf.__libsndfile_version__)"
uv run --isolated --locked --no-dev --extra formats assets/player/stems.py scan /path/to/exports /path/to/mapping.json
uv run --isolated --locked --no-dev --extra formats assets/player/stems.py pack /path/to/mapping.json /path/to/studio
```

Isolation here keeps extra packages out of the normal project environment. It provides no security boundary for decoding untrusted files. The player itself uses PCM WAV previews and needs no codec package. Use `make check-formats` to run generated AIFF and FLAC tests and check PCM16 and PCM24 against SoundFile in a temporary environment.

### Check and update

| Command | Effect |
| --- | --- |
| `make check` | Verify the lockfile, hashed pip export, lint, format, types and tests |
| `make audit` | Query the registry for newer releases and audit the lock, including optional and dev packages |
| `make update` | Refresh stable releases within the declared ranges, audit, regenerate the export and run checks |
| `make export` | Regenerate the default pip requirements after a reviewed lockfile change |

Use a clean working tree for upgrades. Review the diff before committing. The update command stops on failure and leaves changes available for inspection. It never commits, pushes or merges. If a security fix is outside the declared range, review the upstream change and revise the bounds deliberately. Keep uv and the Python interpreter patched separately.

The project disables prereleases. [uv audit](https://docs.astral.sh/uv/reference/cli/#uv-audit) checks known package advisories and requires a network connection. Repeat it before a release. The absence of a report does not guarantee the absence of vulnerabilities.

### Weekly review

[Dependabot](../.github/dependabot.yml) proposes weekly uv, npm, Cargo and GitHub Actions updates. Review each proposal and run the relevant build and compatibility checks before merging.

For Python proposals, review `pyproject.toml` and `uv.lock`, run `make audit`, regenerate the pip export with `make export`, then run `make check` and `make check-formats`. Include an updated export if it changed. Check the [supported package managers](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#package-ecosystem) for lockfile compatibility. [Security alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependabot-yml-file) are a separate repository setting.

## Compare a DAW copy

After importing a dry drum delivery, point `--media` to the independent WAV
copies with their original names. This verifies the edit map and ZIP, then
compares every PCM24 sample in each mono or stereo file while allowing DAW metadata chunks to differ.
It cannot assess region positions, fades, plug-ins or playback routing.

```sh
./baktune delivery verify /delivery/Drums/group.json /delivery/Drums.zip --media "/project/Media/Audio Files"
```

### macOS preview updates

Build on a clean main branch with `tools/mac/free-preview.sh`. Inspect the output and use OpenSSL 3+ to sign only that verified archive. Keep the Ed25519 private key (mode 0600) outside the repository, with a separate secure backup. The helper embeds the matching public key in `desktop/updater/public.hex`.

```sh
BAKTUNE_UPDATE_KEY=/secure/path/update-ed25519.pem tools/mac/sign-preview.sh "$out"
BAKTUNE_TEST_RELEASE="$out" BAKTUNE_TEST_OLD="$previous_app" cargo test --release --locked --manifest-path desktop/updater/Cargo.toml local_roundtrip -- --ignored
```

Use a logged-in macOS session. The test copies the previous app to a disposable directory and fetches the local assets. Publish the matching v0.1.0-preview.N prerelease with BakTune-preview-arm64.zip, BakTune-preview-arm64.zip.sig (64 raw bytes) and SHA256SUMS together. Never replace an existing build. The signature covers the ZIP, including the build number. Release notes are untrusted display text. Key loss requires a manually installed trusted build. Apple Developer ID and notarization remain separate.

The helper exchanges the bundles in place, then waits for the new UI before refreshing an existing runtime. Handled failures before runtime commit trigger rollback. After a forced stop or failed rollback, inspect the app and sibling .baktune-update-* backup before reconnecting. Avoid deleting the backup until the installed build is verified.

## Local development build on Apple silicon

Read [the development checks](verification.md#development-audio) separately
from the released Preview 12 instructions. Use a disposable checkout with
the complete candidate in its own Git index for `tools/mac/build.sh`. The
script copies tracked sources. Build and release outputs go into separate
directories under the checkout’s Git-ignored `artifacts/mac.noindex/` to
keep staging copies out of Spotlight. Each script prints its output directory
on the last line. Both reject symlinks at either staging directory level.
The preview wrapper keeps the verified ZIP and `SHA256SUMS`, removing
its unpacked copy and any build it requested itself. It leaves a supplied app intact.
No neural model or inference engine belongs in its resources. Model tests use
temporary homes and individually verified local files. The development drum
file is import-only. Training, audio corpora and private results stay out of
the app and Git.

The build checks the complete Python and wheel tree against
`tools/mac/runtime-input.sha256`, profiles the embedded copy and checks
the final tree against `tools/mac/runtime.sha256`. The relocated copy of
libpython has its local symbols removed before signing. A second digest in
`pack_policy.py` permits only the exact standard library ZIP at its expected
path. When updating dependencies, review all three inputs, compare
`runtime_probe.py` outputs before and after, and run both source and packaged
tests. Keep the full upstream packages for the CLI and research.

개발 빌드는 [검증 기록](verification.md#development-audio)을 참고한다.
별도 체크아웃의 Git 인덱스에 후보 파일을 모두 갖춘 뒤 `tools/mac/build.sh`를
실행한다. 빌드와 릴리스는 각각 체크아웃 안의 `artifacts/mac.noindex/`
아래에 별도 폴더를 만들어 Git과 Spotlight에서 작업 사본을 제외한다.
두 스크립트 모두 마지막 줄에 결과 폴더를 출력하며 상위 두 폴더가
심볼릭 링크이면 거부한다. 미리보기 스크립트는 검증한 ZIP과 `SHA256SUMS`를
남기고 포장용 사본과 직접 요청한 빌드를 정리한다. 인자로 받은 앱은 보존한다.
기본 앱에는 모델이나 추론
라이브러리를 넣지 않는다. 선택 팩은 임시 홈에서 개별 파일을 검증해 시험한다.
연구용 드럼 파일은 가져오기 전용이다. 학습 데이터·음원·비공개 결과는
앱과 Git에서 제외한다.

빌드는 원본 파이썬·휠 트리, 경량화한 내장 복사본, 정해진 위치의 표준
라이브러리 ZIP을 각각 해시로 검증한다. 내장 libpython의 로컬 심벌을
제거한 뒤 서명한다. 의존성을 갱신할 때 세 해시의 근거를 검토하고
변경 전후 `runtime_probe.py`의 출력과 소스·패키지 검사를 확인한다.
CLI와 연구 환경은 원본 패키지를 유지한다.

## Preview 12 on Apple silicon

The [optional packs](free-preview.md#packs) use the catalog pinned in
`scripts/models/registry.py`. Keep the dedicated runtime and beat files,
`Analysis-Packs-NOTICES.txt` and `Analysis-Packs-SHA256SUMS.txt` separate
from the app archive. The updater's `SHA256SUMS` has exactly one entry for
the app ZIP. Do not repack or replace assets under a published tag. A new
model version needs a reviewed digest, size, URL, compatibility check and
an updated third-party notice. Keep the Spotify artifact upstream.

Build from a clean main checkout with `tools/mac/free-preview.sh`. Use
`BAKTUNE_FEEDBACK_LIVE=1 tools/mac/free-preview.sh` for a distribution
with the user-confirmed feedback form enabled. The build
verifies its runtime against the release's `tools/mac/runtime.sha256`
before embedding Python 3.12.13 and the scientific libraries. The deployment
target is macOS 13. The app can set up its local engine offline. Connecting
a cloud assistant still requires that assistant's usual network access.

Keep the app in a stable Applications folder. The managed snapshot under
Application Support/BakTune uses the interpreter inside that app. Reopen
setup after moving the app to refresh the pairing. If interrupted during
an update, keep the backup until setup and a test scan succeed. Quit the
player and AI clients before restoring a backup and reopening setup.

The desktop host owns the windows. Its worker is a separate process.
After a transport failure only scan, share_status and setup_hint may be
replayed once. Check the actual project state before repeating a write.
Local diagnostics record bounded operation, outcome and timing data.
Pruning on write retains at most 256 events and removes events over 14
days old.

Run `.venv/bin/python tools/mac/check-notices.py "$app"` against a packaged
app to check the bundled attribution file generation and mismatch detection.
Run `.venv/bin/python tools/mac/verify_preview.py "$out"` with the release
directory from the same commit to check the actual archive. Both checks need the matching local
Cargo registry and desktop dependencies. After changing runtimes, also run
the old preview's updater against the new package in a disposable home with
`BAKTUNE_TEST_CONNECTED=1` to exercise connection migration.

For a release build with feedback enabled, run
`.venv/bin/python desktop/check-owner.py "$app/Contents/MacOS/BakTune"`
to exercise launch forwarding, closed pipes, draft isolation and song scope
in a disposable home. Use `.venv/bin/python tools/mac/check-engine.py "$app" --restarts 100 --hours 8`
for an extended run with synthetic audio.
