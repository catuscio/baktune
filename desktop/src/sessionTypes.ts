export const instruments = ["drums", "guitar", "bass"] as const;
export type Instrument = (typeof instruments)[number];
export type Performance = {
  instrument: Instrument;
  style?: string;
  confirmed: boolean;
};

type Translate = (ko: string, en: string) => string;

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
} & Record<string, string | number | null | undefined>;

type ModelEvidence = Partial<
  Record<"beats" | "guitar", { pack: string; status: string }>
>;

// Project snapshots carry the outcome only. Raw analysis may also include
// sample positions, source IDs and other metadata local to the engine.
export function modelOutcomes(evidence?: ModelEvidence) {
  const result: ModelEvidence = {};
  const { beats, guitar } = evidence ?? {};
  if (
    beats &&
    ["small", "full"].includes(beats.pack) &&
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
  return result.beats || result.guitar ? result : undefined;
}

export function fallbackMessage(
  evidence: ModelEvidence | undefined,
  t: Translate,
) {
  const outcomes = modelOutcomes(evidence);
  const names = [];
  if (outcomes?.beats?.status === "dsp_fallback")
    names.push(
      outcomes.beats.pack === "small" ? "Beat This! Small" : "Beat This! Full",
    );
  if (outcomes?.guitar?.status === "dsp_fallback") names.push("Basic Pitch");
  if (!names.length) return null;
  const packs = names.join(", ");
  return t(
    `${packs} 모델을 사용할 수 없어 기본 분석으로 계속했어요.`,
    `Built-in analysis continued without ${packs}.`,
  );
}

export type Timing = {
  model_evidence?: ModelEvidence;
  count: number;
  bars: number;
  candidates: Candidate[];
  sources?: Record<string, string>;
  cached: boolean;
};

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
