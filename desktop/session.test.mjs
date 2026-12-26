import { projectToken, resumeEntry } from "./src/sessionResume.ts";
import assert from "node:assert/strict";
import test from "node:test";
import {
  adjustSection,
  bassListeningTimes,
  candidateEvidence,
  canLink,
  canReference,
  estimateExpired,
  instrumentLabel,
  instruments,
  layoutFor,
  mainTrack,
  referenceDelta,
  sectionFromCandidate,
  modelOutcomes,
  fallbackMessage,
  selectedCheck,
} from "./src/sessionTypes.ts";

test("candidate evidence separates onset, timing and edit review in both languages", () => {
  const en = (_, value) => value;
  const ko = (value) => value;
  const original = {
    bar: 2,
    beat: 3,
    sub: "&",
    sample: 200,
    confidence: 0.98,
    uncertainty_ms: 3.25,
  };
  assert.deepEqual(candidateEvidence(original, en), []);
  const row = {
    ...original,
    detection_basis: "secondary",
    location_basis: "estimated",
    timing_basis: "deviation",
    edit_basis: "held",
  };
  assert.deepEqual(candidateEvidence(row, en), [
    "Detection · secondary cue",
    "Onset · estimated uncertainty 3.25 ms",
    "Timing · differs from pattern",
    "Edit · proposal held",
  ]);
  assert.deepEqual(candidateEvidence(row, ko), [
    "검출 · 보조 단서",
    "시작 위치 · 추정 불확실성 3.25 ms",
    "타이밍 · 반복 패턴과 차이",
    "편집 · 제안 보류",
  ]);
  assert.deepEqual(
    sectionFromCandidate(row, 10),
    sectionFromCandidate(original, 10),
  );
});

test("candidate evidence never infers missing dimensions or displays invalid estimates", () => {
  const en = (_, value) => value;
  for (const uncertainty_ms of [-1, NaN, Infinity, "3", null, undefined]) {
    assert.deepEqual(
      candidateEvidence({ location_basis: "estimated", uncertainty_ms }, en),
      ["Onset · uncertainty unknown"],
    );
  }
  assert.deepEqual(
    candidateEvidence(
      {
        detection_basis: "future",
        location_basis: "unknown",
        uncertainty_ms: 5,
        timing_basis: "protected",
      },
      en,
    ),
    ["Onset · uncertainty unknown", "Timing · protected"],
  );
  assert.deepEqual(
    candidateEvidence(
      {
        detection_basis: "marker",
        timing_basis: "within_pattern",
        edit_basis: "preview_needed",
      },
      en,
    ),
    [
      "Detection · onset marker",
      "Timing · within pattern",
      "Edit · preview needed",
    ],
  );
});

test("an automatic tempo expires separately from a manual BPM", () => {
  const hint = { id: "initial", estimated: true, bpm: 112 };
  assert.equal(estimateExpired("initial", 112, hint), false);
  for (const changed of [
    null,
    undefined,
    { ...hint, id: "replacement" },
    { ...hint, estimated: false },
    { ...hint, bpm: 224 },
  ]) {
    assert.equal(estimateExpired("initial", 112, changed), true);
    assert.equal(estimateExpired(undefined, 112, changed), false);
  }
});

test("bass review samples stay local, and ensemble has a distinct outcome", () => {
  const beats = { pack: "ensemble", status: "dsp_fallback" };
  const bass = { pack: "bass", status: "evidence" };
  const model_evidence = {
    beats,
    bass: {
      ...bass,
      review_only: true,
      review_samples: [11025, 22050, -1, 88200, "raw"],
    },
  };
  assert.deepEqual(modelOutcomes(model_evidence), { beats, bass });
  const timing = { model_evidence, sample_rate: 44100, frames: 88200 };
  assert.deepEqual(bassListeningTimes(timing), ["0.25", "0.50"]);
  assert.deepEqual(bassListeningTimes({ ...timing, sample_rate: 0 }), []);
  assert.deepEqual(
    bassListeningTimes({ ...timing, model_evidence: { bass } }),
    [],
  );
  assert.equal(modelOutcomes({ bass: beats }), undefined);
  assert.match(
    fallbackMessage(model_evidence, (_, en) => en),
    /Small \+ Full/,
  );
  assert.match(
    fallbackMessage({ bass: { ...bass, status: "dsp_fallback" } }, (ko) => ko),
    /Basic Pitch/,
  );
});

test("share only recognized model outcomes and localize fallback", () => {
  const ko = (label) => label;
  const en = (_, label) => label;
  const beats = { pack: "small", status: "dsp_fallback" };
  const guitar = { pack: "guitar", status: "dsp_fallback" };
  const drums = { pack: "drums", status: "evidence" };
  const input = {
    drums: { ...drums, positions: [15] },
    beats: { ...beats, path: "/private/song", downbeats: [5] },
    guitar: { ...guitar, source: "private" },
    extra: "private",
  };
  assert.deepEqual(modelOutcomes(input), { beats, guitar, drums });
  assert.deepEqual(modelOutcomes({ drums }), { drums });
  assert.equal(fallbackMessage({ drums }, en), null);
  const missing = { drums: { ...drums, status: "dsp_fallback" } };
  assert.match(fallbackMessage(missing, ko), /Drum Bleed.*기본 분석/);
  assert.match(fallbackMessage(missing, en), /Built-in analysis.*Drum Bleed/);
  assert.equal(modelOutcomes({ drums: guitar }), undefined);
  assert.equal(
    modelOutcomes({ drums: { ...drums, status: "agree" } }),
    undefined,
  );
  assert.match(
    fallbackMessage(input, ko),
    /Beat This! Small, Basic Pitch.*기본 분석/,
  );
  assert.match(
    fallbackMessage({ guitar }, en),
    /Built-in analysis.*Basic Pitch/,
  );
  assert.equal(
    fallbackMessage({ beats: { pack: "full", status: "unknown" } }, en),
    null,
  );
  assert.equal(fallbackMessage(undefined, ko), null);
  assert.equal(modelOutcomes(undefined), undefined);
  assert.equal(
    modelOutcomes({
      beats: { pack: "/private", status: "agree" },
      guitar: { pack: "guitar", status: "/private" },
    }),
    undefined,
  );
});

const source = (id, role, props) => ({
  id,
  name: id + ".wav",
  role,
  channels: 1,
  frames: 480000,
  rate: 48000,
  ...props,
});

test("every performance can start from unnamed mono or stereo tracks", () => {
  assert.deepEqual(
    instruments.map((i) => instrumentLabel(i, (ko) => ko)),
    ["드럼", "기타", "베이스"],
  );
  assert.deepEqual(
    instruments.map((i) => instrumentLabel(i, (_, en) => en)),
    ["Drums", "Guitar", "Bass"],
  );
  for (const instrument of instruments) {
    assert.ok(canLink(instrument, "other"));
    for (const role of ["vocal", "skip", "backing", "unrecognized"])
      assert.equal(canLink(instrument, role), false);
    for (const role of ["other", "skip", "unrecognized"])
      assert.equal(canReference(instrument, role), false);
    assert.ok(canReference(instrument, "vocal"));
    assert.ok(
      canLink(instrument, instrument === "drums" ? "kick" : instrument),
    );
    const tracks = [
      source("ignore", "other", { rate: 96000 }),
      source("peripheral", "other"),
      source("primary", "other", { channels: 2 }),
    ];
    const microphones = ["primary", "peripheral"];
    const plan = layoutFor(instrument, tracks, microphones);
    assert.equal(plan.roles.ignore, "skip");
    assert.equal(plan.incompatible, undefined);
    assert.equal(plan.anchor, tracks[2]);
    assert.equal(mainTrack({ tracks, microphones }), tracks[2]);
  }
});

test("only an explicitly selected take moves, another take can be the reference", () => {
  for (const instrument of ["guitar", "bass"]) {
    const tracks = [
      source("A", instrument),
      source("A-amp", instrument),
      source("double", instrument),
      source("guide", "kick"),
    ];
    const plan = layoutFor(instrument, tracks, ["A", "A-amp"]);
    assert.deepEqual(
      plan.backing.map((x) => x.id),
      ["double", "guide"],
    );
  }
  assert.ok(canLink("guitar", "lead"));
  assert.ok(canLink("guitar", "rhythm"));
  assert.equal(canLink("guitar", "bass"), false);
  assert.equal(canLink("bass", "guitar"), false);
  assert.equal(canLink("drums", "guitar"), false);
  assert.equal(canReference("drums", "room"), false);
});

test("only linked targets need an identical end, all monitored takes must share rate", () => {
  for (const instrument of instruments) {
    const tracks = [
      source("guide", "vocal", { frames: 420000 }),
      source("a", "other"),
      source("b", "other", { frames: 481000 }),
    ];
    const one = layoutFor(instrument, tracks, ["a"]);
    assert.equal(one.incompatible, undefined);
    assert.equal(one.differentEnds, true);
    assert.equal(
      layoutFor(instrument, tracks, ["a", "b"]).incompatible,
      tracks[2],
    );
    tracks[0].rate = 44100;
    assert.equal(layoutFor(instrument, tracks, ["a"]).incompatible, tracks[0]);
    tracks[0].role = "skip";
    assert.equal(layoutFor(instrument, tracks, ["a"]).incompatible, undefined);
  }
});

test("exact reference data, including zero and unknown, takes precedence over role estimates", () => {
  const lead = source("guide", "lead");
  const c = { lead: "-11", ms: 19 };
  assert.equal(referenceDelta(c), null);
  assert.equal(referenceDelta(c, lead), -11);
  assert.equal(referenceDelta({ ...c, lead: "" }, lead), null);
  assert.equal(referenceDelta({ ...c, reference_ms: null }, lead), null);
  assert.equal(referenceDelta({ ...c, reference_ms: 0 }, lead), 0);
  assert.equal(
    referenceDelta({ ...c, reference_ms: 12 }, source("kick", "kick")),
    12,
  );
});

test("preserve the measured sample until the target moves, never invent one", () => {
  const row = sectionFromCandidate(
    { bar: 7, beat: 3, sub: "a", sample: 677899 },
    -12.4,
  );
  assert.deepEqual(row, {
    bar: 7,
    first: 7,
    last: 7,
    beat: 3.75,
    sample: 677899,
    ms: 12.4,
  });
  for (const [key, value] of [
    ["ms", 9],
    ["first", 6],
    ["last", 8],
    ["beat", 3.75],
  ]) {
    assert.equal(adjustSection(row, key, value).sample, 677899);
  }
  assert.ok(!("sample" in adjustSection(row, "beat", 3.5)));
  assert.ok(!("sample" in adjustSection(row, "bar", 8)));
  assert.ok(
    !("sample" in sectionFromCandidate({ bar: 1, beat: 1, sub: "1" }, 10)),
  );
});

test("report only checks for the selected edit and distinguish missing checks", () => {
  const warning = { status: "REVIEW", warnings: ["reuse"] };
  const quality = { 1: { B: warning, C: { status: "PASS", warnings: [] } } };
  assert.equal(selectedCheck(quality, "1", "B"), warning);
  assert.equal(selectedCheck(quality, "1", "C"), undefined);
  assert.equal(selectedCheck(quality, "1", "A"), undefined);
  assert.equal(selectedCheck(quality, "1", null), undefined);
  assert.equal(selectedCheck(quality, "2", "B")?.status, "UNKNOWN");
  assert.equal(selectedCheck(undefined, "1", "B")?.status, "UNKNOWN");
});

test("an update never falls back to another recent song", () => {
  const a = { path: "/one/곡.baktune" };
  const b = { path: "/two/곡.baktune" };
  const mode = "restore:" + projectToken(a.path);
  assert.equal(resumeEntry([b, a], mode), a);
  assert.equal(resumeEntry([b], mode), undefined);
  assert.equal(resumeEntry([b], "restore:1"), undefined);
  assert.equal(resumeEntry([b, a], "recent"), b);
});
