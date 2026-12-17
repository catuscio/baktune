export const referenceRoles = [
  "rhythm",
  "lead",
  "bass",
  "guitar",
  "backing",
  "vocal",
];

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
