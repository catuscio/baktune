export const instruments = ["drums", "guitar", "bass"] as const;
export type Instrument = (typeof instruments)[number];
export type Performance = {
  instrument: Instrument;
  style?: string;
  confirmed: boolean;
};

type Translate = (ko: string, en: string) => string;

// Keep the origin of a prefilled BPM even if the player changes instrument
// or adds a meter map. A typed or explicitly confirmed BPM has no origin ID.
export function estimateExpired(
  source: string | undefined,
  bpm: number,
  hint?: { id: string; estimated?: boolean; bpm: number } | null,
) {
  return (
    source !== undefined &&
    (hint?.id !== source || hint.estimated !== true || hint.bpm !== bpm)
  );
}

export function instrumentLabel(instrument: Instrument, t: Translate) {
  return instrument === "drums" ? t("드럼", "Drums") : roleLabel(instrument, t);
}

export const techniques = {
  guitar: ["picked", "strum", "arpeggio", "legato", "slide"],
  bass: ["finger", "picked", "slap", "slide"],
};
const techniqueNames: Record<string, [string, string]> = {
  picked: ["피킹", "Picked"],
  strum: ["스트로크", "Strumming"],
  arpeggio: ["아르페지오", "Arpeggio"],
  legato: ["레가토", "Legato"],
  slide: ["슬라이드", "Slide"],
  finger: ["핑거", "Fingerstyle"],
  slap: ["슬랩", "Slap"],
};

export function techniqueLabel(style: string, t: Translate) {
  return Object.hasOwn(techniqueNames, style)
    ? t(...techniqueNames[style])
    : style;
}

export const referenceRoles = [
  "rhythm",
  "lead",
  "bass",
  "guitar",
  "backing",
  "vocal",
];

export const roleNames: Record<string, [string, string]> = {
  kick: ["킥", "Kick"],
  snare: ["스네어", "Snare"],
  bottom: ["스네어 하단", "Snare bottom"],
  hat: ["하이햇", "Hi-hat"],
  ride: ["라이드 심벌", "Ride cymbal"],
  tom: ["탐", "Tom"],
  oh: ["오버헤드", "Overhead"],
  room: ["룸", "Room"],
  drum: ["그 외 드럼 마이크", "Other drum mic"],
  guitar: ["기타", "Guitar"],
  backing: ["그 외 반주", "Other backing"],
  bass: ["베이스", "Bass"],
  rhythm: ["리듬 기타", "Rhythm guitar"],
  lead: ["리드 기타", "Lead guitar"],
  vocal: ["보컬", "Vocals"],
  other: ["미지정", "Unassigned"],
  skip: ["제외", "Exclude"],
};

export function roleLabel(role: string, t: Translate) {
  return Object.hasOwn(roleNames, role) ? t(...roleNames[role]) : role;
}

export function canLink(instrument: Instrument, role: string) {
  if (role === "other") return true;
  if (instrument === "bass") return role === "bass";
  if (instrument === "guitar")
    return ["guitar", "rhythm", "lead"].includes(role);
  return (
    Object.hasOwn(roleNames, role) &&
    role !== "skip" &&
    !referenceRoles.includes(role)
  );
}

export function canReference(instrument: Instrument, role: string) {
  if (instrument === "drums") return referenceRoles.includes(role);
  return Object.hasOwn(roleNames, role) && role !== "other" && role !== "skip";
}

export type Track = {
  name: string;
  id: string;
  role: string;
  rate: number;
  frames: number;
  channels: number;
  format: string;
  eligible: boolean;
  status?: string;
  error?: string;
};

// Keep only the selected performance and playable backing. Unassigned files
// can still be selected explicitly, regardless of their names.
export function layoutFor(
  instrument: Instrument,
  tracks: Track[],
  targets: string[],
) {
  const active = new Set(targets);
  const anchor = tracks.find((x) => x.id === targets[0]);
  const backing = tracks.filter(
    (x) => !active.has(x.id) && canReference(instrument, x.role),
  );
  const roles = Object.fromEntries(
    tracks.map((x) => [
      x.id,
      active.has(x.id) || canReference(instrument, x.role) ? x.role : "skip",
    ]),
  );
  const incompatible =
    anchor &&
    tracks.find(
      (x) =>
        roles[x.id] !== "skip" &&
        (x.frames <= 0 ||
          x.rate !== anchor.rate ||
          ![1, 2].includes(x.channels) ||
          (active.has(x.id) && x.frames !== anchor.frames)),
    );
  return {
    anchor,
    backing,
    roles,
    incompatible,
    differentEnds: !!anchor && backing.some((x) => x.frames !== anchor.frames),
  };
}

export function mainTrack(project: { tracks: Track[]; microphones: string[] }) {
  return project.tracks.find((x) => x.id === project.microphones[0]);
}
export type Section = {
  first: number;
  last: number;
  bar: number;
  beat: number;
  ms: number;
  sample?: number;
};

export type Candidate = {
  bar: number;
  beat: number;
  sub: string;
  source: string;
  ms: number;
  flags?: string;
  reference_ms?: number | null;
  sample?: number;
  local_ms?: number;
  hold_ms?: number | null;
  gap_ms?: number | null;
  attack_db_rel?: number | null;
  uncertainty_ms?: number | null;
  detection_basis?: "marker" | "secondary" | "unknown";
  location_basis?: "estimated" | "unknown";
  timing_basis?: "within_pattern" | "deviation" | "unresolved" | "protected";
  edit_basis?: "preview_needed" | "held" | "unknown";
} & Record<string, string | number | null | undefined>;

// Older analyses may carry raw scores without any interpretation.
export function candidateEvidence(c: Candidate, t: Translate) {
  const lines: string[] = [];
  switch (c.detection_basis) {
    case "marker":
      lines.push(t("검출 · 시작점 표시", "Detection · onset marker"));
      break;
    case "secondary":
      lines.push(t("검출 · 보조 단서", "Detection · secondary cue"));
      break;
    case "unknown":
      lines.push(t("검출 · 근거 불명", "Detection · unknown basis"));
  }
  const ms = c.uncertainty_ms;
  if (
    c.location_basis === "estimated" &&
    typeof ms === "number" &&
    Number.isFinite(ms) &&
    ms >= 0
  ) {
    lines.push(
      t(
        `시작 위치 · 추정 불확실성 ${ms} ms`,
        `Onset · estimated uncertainty ${ms} ms`,
      ),
    );
  } else if (
    c.location_basis === "unknown" ||
    c.location_basis === "estimated"
  ) {
    lines.push(t("시작 위치 · 불확실성 미상", "Onset · uncertainty unknown"));
  }
  switch (c.timing_basis) {
    case "within_pattern":
      lines.push(t("타이밍 · 반복 패턴 범위 안", "Timing · within pattern"));
      break;
    case "deviation":
      lines.push(
        t("타이밍 · 반복 패턴과 차이", "Timing · differs from pattern"),
      );
      break;
    case "unresolved":
      lines.push(t("타이밍 · 판단 보류", "Timing · unresolved"));
      break;
    case "protected":
      lines.push(t("타이밍 · 보호 대상", "Timing · protected"));
  }
  switch (c.edit_basis) {
    case "preview_needed":
      lines.push(t("편집 · 미리듣기 필요", "Edit · preview needed"));
      break;
    case "held":
      lines.push(t("편집 · 제안 보류", "Edit · proposal held"));
      break;
    case "unknown":
      lines.push(t("편집 · 미평가", "Edit · not assessed"));
  }
  return lines;
}

type ModelOutcome = { pack: string; status: string };
type ModelEvidence = {
  beats?: ModelOutcome;
  guitar?: ModelOutcome & { sustained?: number; corroborated?: number };
  drums?: ModelOutcome;
  bass?: ModelOutcome & {
    review_only?: boolean;
    review_count?: number;
    review_samples?: number[];
  };
};

// Project snapshots carry the outcome only. Raw analysis may also include
// sample positions, source IDs and other metadata local to the engine.
export function modelOutcomes(evidence?: ModelEvidence) {
  const result: ModelEvidence = {};
  const { beats, guitar, bass, drums } = evidence ?? {};
  if (
    beats &&
    ["small", "full", "ensemble"].includes(beats.pack) &&
    ["agree", "different", "half_double", "unknown", "dsp_fallback"].includes(
      beats.status,
    )
  )
    result.beats = { pack: beats.pack, status: beats.status };
  if (
    guitar?.pack === "guitar" &&
    ["evidence", "dsp_fallback"].includes(guitar.status)
  )
    result.guitar = { pack: guitar.pack, status: guitar.status };
  if (
    drums?.pack === "drums" &&
    ["evidence", "dsp_fallback"].includes(drums.status)
  )
    result.drums = { pack: drums.pack, status: drums.status };
  if (
    bass?.pack === "bass" &&
    ["evidence", "dsp_fallback"].includes(bass.status)
  )
    result.bass = { pack: bass.pack, status: bass.status };
  return Object.keys(result).length ? result : undefined;
}

export function fallbackMessage(
  evidence: ModelEvidence | undefined,
  t: Translate,
) {
  const outcomes = modelOutcomes(evidence);
  const names = [];
  if (outcomes?.beats?.status === "dsp_fallback")
    names.push(
      outcomes.beats.pack === "ensemble"
        ? "Beat This! Small + Full"
        : outcomes.beats.pack === "small"
          ? "Beat This! Small"
          : "Beat This! Full",
    );
  if (
    outcomes?.guitar?.status === "dsp_fallback" ||
    outcomes?.bass?.status === "dsp_fallback"
  )
    names.push("Basic Pitch");
  if (outcomes?.drums?.status === "dsp_fallback") names.push("Drum Bleed");
  if (!names.length) return null;
  const packs = names.join(", ");
  return t(
    `${packs} 모델을 사용할 수 없어 기본 분석으로 계속했어요.`,
    `Built-in analysis continued without ${packs}.`,
  );
}

export type Timing = {
  model_evidence?: ModelEvidence;
  sample_rate?: number;
  frames?: number;
  count: number;
  bars: number;
  candidates: Candidate[];
  sources?: Record<string, string>;
  cached: boolean;
};

export function bassListeningTimes(analysis: Timing) {
  const bass = analysis.model_evidence?.bass;
  const rate = analysis.sample_rate;
  if (
    !rate ||
    !Number.isFinite(rate) ||
    rate <= 0 ||
    bass?.pack !== "bass" ||
    bass.status !== "evidence" ||
    bass.review_only !== true ||
    !Array.isArray(bass.review_samples)
  )
    return [];
  return bass.review_samples
    .filter(
      (sample) =>
        Number.isSafeInteger(sample) &&
        sample >= 0 &&
        sample < (analysis.frames ?? 0),
    )
    .slice(0, 4)
    .map((sample) => (sample / rate).toFixed(2));
}

export function referenceDelta(c: Candidate, selected?: Track) {
  if (!selected) return null;
  const delta = Object.hasOwn(c, "reference_ms")
    ? c.reference_ms
    : referenceRoles.includes(selected.role)
      ? c[selected.role]
      : null;
  return delta !== "" && delta != null && Number.isFinite(Number(delta))
    ? Number(delta)
    : null;
}

export function sectionFromCandidate(c: Candidate, delta: number): Section {
  return {
    first: c.bar,
    last: c.bar,
    bar: c.bar,
    beat: c.beat + Math.max(0, ["1", "e", "&", "a"].indexOf(c.sub)) * 0.25,
    ms: -delta,
    ...(Number.isSafeInteger(c.sample) && c.sample! >= 0
      ? { sample: c.sample }
      : {}),
  };
}

export function adjustSection(
  row: Section,
  field: Exclude<keyof Section, "sample">,
  value: number,
) {
  const updated = { ...row, [field]: value };
  if ((field === "bar" || field === "beat") && row[field] !== value)
    delete updated.sample;
  return updated;
}

type Check = {
  status: "PASS" | "REVIEW" | "UNKNOWN" | "N/A";
  warnings: string[];
};
export function selectedCheck(
  quality: Record<string, Record<string, Check>> | undefined,
  section: string,
  code?: string | null,
): Check | undefined {
  if (!code || code === "A") return;
  const check = quality?.[section]?.[code];
  if (check?.status === "REVIEW" || check?.status === "UNKNOWN") return check;
  if (check?.status !== "PASS" && check?.status !== "N/A")
    return { status: "UNKNOWN", warnings: [] };
}

export function checkLabel(check: Check, t: Translate) {
  return check.status === "REVIEW"
    ? t("연결부 확인 권장", "Check the joins")
    : t("판단 근거 부족 · 직접 듣기", "Limited evidence · listen again");
}
