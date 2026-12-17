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

export function roleLabel(role: string, t: (ko: string, en: string) => string) {
  return Object.hasOwn(roleNames, role) ? t(...roleNames[role]) : role;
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
export type Section = {
  first: number;
  last: number;
  bar: number;
  beat: number;
  ms: number;
};
