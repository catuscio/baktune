# Review to delivery

Use unique working directories outside the skill. Keep the browser origin, port and review ID stable while collecting decisions. Preserve the old studio and snapshot when revisiting a choice. Give new audio a fresh version ID and export an updated snapshot after listening. Never infer approval from the last selected button.

## Build a review from aligned WAVs

Use `scripts/prepare.py` for drums, guitar or bass. Choose one performance and confirm which files captured it at the same time. An amp and DI from one take can move together. A different take, a doubled part or a backing track stays separate. Each target file can be mono or stereo, PCM24 or float32 WAV. Set `instrument` to `drums`, `guitar` or `bass`. Old plans without this field use `drums`.

Here, four seconds at 48 kHz and 120 BPM span two bars. Version B delays one passage by 480 frames (10 ms) and returns to the original position.

```json
{
  "project":"song-take-1",
  "song":"Example",
  "instrument":"drums",
  "aligned":true,
  "bpm":120,
  "beats":4,
  "downbeatFrame":0,
  "sources":[
    {"file":"raw/Kick.wav","name":"01 Kick.wav"},
    {"file":"raw/Snare.wav","name":"02 Snare.wav"},
    {"file":"raw/OH L.wav","name":"03 Overhead L.wav"},
    {"file":"raw/OH R.wav","name":"04 Overhead R.wav"}
  ],
  "matrix":[[0.5,0.5],[0.35,0.35],[0.3,0.05],[0.05,0.3]],
  "parts":[{"file":"raw/Guitar.wav","label":"Guitar","role":"part"}],
  "sections":{
    "1":{
      "title":"Return",
      "start":0,
      "end":192000,
      "bars":[1,2],
      "take":[0,192000],
      "labels":{"A":"Original","B":"Later"},
      "versions":{"A":[],"B":[[60000,480,1000,"half"],[85000,0,1000,"half"]]}
    }
  },
  "timing":{"rows":[[1,12,"S",-10,10,0]]}
}
```

- File paths resolve from the config. Each matrix row gives one or two preview coefficients for a physical channel. In source order count mono once and stereo twice, left then right. For one mono file followed by a stereo file, `[[0.5,0.5],[0.5,0],[0,0.5]]` centers the first file and preserves the stereo pair. The matrix affects listening only. Use one origin and sample rate throughout. Only the linked recordings must have the same length. Monitor parts may end earlier or later. Optional part roles are `part`, `click` and `vocal`. Optional top-level `groups` uses the [dry audit indices](review.md).
- Use consecutive section IDs beginning at 1. `start` and `end` bound the listening window in full-song frames, with the end excluded. Start on a bar. `bars` is an inclusive focus range. The optional `take` pair defines the absolute half-open range to assemble and defaults to the whole window. Do not assign padding to two edits.
- Each version uses local [edit rows](review.md#common-edit-map) relative to its listening window. A is unedited. All delays must return to zero. Include enough handles for both arms and keep fades away from attacks. Timing rows are optional display markers. Provide measured values or omit them. Add `"locale":"ko"` for Korean controls.
- To request a measured move, the list form `"sections":[{"first":1,"last":2,"bar":1,"beat":3,"sample":48240,"ms":-5}]` addresses a zero-based source frame. BakTune compares fade positions without changing the requested destination. Check the resulting plan. Explicit maps like the one above keep their exact joins.
- Distinct review projects need distinct IDs. Keep source hashes pinned in the generated plan. Do not modify the plan or reuse a version letter for changed audio after approval.

```sh
uv run --locked scripts/prepare.py session.json review-01
uv run --locked assets/player/serve_studio.py review-01/studio --port 18775
```

Open [the local player](http://127.0.0.1:18775/index.html?1). Listen in context. Approve one version per section and settle every Revisit flag. In Details, choose **Export decisions**. Keep the downloaded `snapshot.json` in the private session directory. Alternatively evaluate [review_snapshot.js](../assets/player/review_snapshot.js) on the correct tab and save its return value.

## Assemble and verify

```sh
uv run --locked scripts/delivery.py build review-01/plan.json snapshot.json release-01
uv run --locked scripts/delivery.py verify release-01/Drums/group.json release-01/Drums.zip --receipt release-01/receipt.json
```

For guitar or bass substitute `Guitar/group.json` and `Guitar.zip`, or `Bass/group.json` and `Bass.zip`. To build a private listening copy, run `uv run --locked scripts/final_player.py review-01/plan.json release-01 listen-01`. This checks the receipt and uses only the delivered take per section. The backing layers come from the reviewed windows.

The builder requires explicit schema 2 decisions for every section in the same review project. It checks source, preview WAV and dry hashes and reconstructs the monitor within one PCM16 step. The monitor hash covers the full WAV bytes. The builder rejects cuts across a fade or active delay. Only identical whole claims can be deduplicated. Split conflicting ownership explicitly, then listen through both joins again.

[Dry hashes](../scripts/delivery.py) preserve the old PCM24-only format. SHA-256 covers the full frame-major matrix of signed 24-bit sample codes stored as little-endian 32-bit integers. With any float32 recording, the hash starts with `BakTune performance v1`, then includes each file in source order. Each contributes its subtype and channel count (for example `FLOAT/2/`) followed by its interleaved little-endian float32 values or PCM24 codes in 32-bit containers.

Unclaimed samples come from the original recordings. The renderer applies the selected shared delays and fades, without bus processing, normalization, time stretching or polarity changes. Verify every exported channel, sample rate, frame count, edit map and archived file. The ZIP contains dry WAVs in source order. Keep `group.json` and `receipt.json` locally with the plan and snapshot. These records can contain file paths, review history and identifying information. Revalidate the receipt against a trusted copy after a transfer.

Run [audio audits](fill-review.md) for supported layouts and listen to the assembled boundaries, tails, mono fold-down and the [actual DAW output](logic.md). Passing the file checks alone establishes no listening preference. A receipt can detect accidental changes. It is not a digital signature.

## Existing review windows

For a previous studio or pre-rendered exports, selection files can specify `{"sections":[2,5],"version":"D"}` or `{"section":2,"version":"D"}`. Separate files can select different versions. Check the current browser state and record historical gaps explicitly.

```sh
uv run --locked scripts/approvals.py STUDIO_DIR snapshot.json selection1.json selection2.json
uv run --locked scripts/review_plan.py STUDIO_DIR versions.json snapshot.json
```

```json
{"bars":[1,8],"frames_per_bar":96000,"sections":{"1":{"version":"A"},"2":{"version":"D"}}}
```

Add a known approval-time `sha256` to each section to detect replacement of a preview. A newly computed hash cannot establish historical identity. A stored cancellation overrides older confirmation. `uncovered` lists bars outside all windows. `padding_only` lists bars heard only as context. Explicit `last` overrides fixed frames per bar. The `inventory` callback can also compare each monitored mix in PCM16 units.

Use `compare_shared` with an aligned dry reader to compare overlapping claims. A winning owner requires approval evidence. Use `ownership` for identical ranges and `boundaries` to find cuts through live edits. These helpers do not establish missing dry hashes. Rebuild a verified review and get fresh approval before automated delivery of a legacy project.

## Retention

Protect raw media, active projects, source maps, selected renders, approval history, final deliveries, checksums, backups and every dependency needed to recover them. Check open DAW documents and references outside the scanned tree. Package internals and unknown files stay protected. A matching filename or byte count cannot establish safe removal.

```sh
uv run --locked scripts/maintenance.py plan /path/to/session retention.json > retention-report.json
uv run --locked scripts/maintenance.py compare /path/to/project/player-template
```

Use `{"keep":["raw","release-01","review-01"],"retired":{"scratch/test.wav":"replace-with-full-sha256"}}`. Only explicitly retired exports with matching digests are considered. The report highlights exact duplicates of keepers and never deletes files. Verify backup restoration independently and obtain scope-specific permission before any destructive cleanup. The compare command reports drift against the bundled template. Add `--strict` to reject extra files as well.
