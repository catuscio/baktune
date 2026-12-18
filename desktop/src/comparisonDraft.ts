import type { Section } from "./sessionTypes";

export type DraftStatus =
  | "idle"
  | "restored"
  | "saving"
  | "saved"
  | "failed"
  | "conflict"
  | "unreadable";

type Reply = {
  draftToken?: string | null;
  sections?: Section[];
  conflict?: boolean;
};
type Write = {
  revision: number;
  draftToken: string | null;
  sections: Section[];
};

// One writer per open project. Rapid edits replace the waiting snapshot, never
// the one already in flight. Each write must use the previous reply's token.
export class ComparisonDraft {
  private send: (args?: Write) => Promise<Reply>;
  private notify: (status: DraftStatus) => void;
  private revision: number;
  private queued?: Section[];
  private writing?: Promise<boolean>;
  private status: DraftStatus = "idle";
  token: string | null = null;

  constructor(
    revision: number,
    send: (args?: Write) => Promise<Reply>,
    notify: (status: DraftStatus) => void,
  ) {
    this.revision = revision;
    this.send = send;
    this.notify = notify;
  }

  private change(status: DraftStatus) {
    this.status = status;
    this.notify(status);
  }

  get active() {
    return !!(this.token || this.queued || this.status === "unreadable");
  }

  async restore() {
    try {
      const { draftToken, sections } = await this.send();
      if (!sections || draftToken === undefined) throw Error();
      this.token = draftToken;
      this.change(sections.length ? "restored" : "idle");
      return sections;
    } catch {
      // A broken sidecar must not stop playback, or be overwritten silently.
      this.change("unreadable");
      return [];
    }
  }

  edit(rows: Section[]) {
    this.queued = rows;
    return this.flush();
  }

  private async save(sections: Section[]) {
    this.change("saving");
    try {
      const { draftToken, conflict } = await this.send({
        revision: this.revision,
        draftToken: this.token,
        sections,
      });
      if (conflict) {
        this.change("conflict");
        return false;
      }
      if (draftToken === undefined) throw Error();
      this.token = draftToken;
      if (this.queued === sections || !sections.length) {
        this.queued = undefined;
        this.change(sections.length ? "saved" : "idle");
      }
      return true;
    } catch {
      this.change(sections.length ? "failed" : "saved");
      return false;
    }
  }

  async flush() {
    while (this.queued) {
      if (this.status === "conflict") return false;
      this.writing ??= this.save(this.queued).finally(() => {
        this.writing = undefined;
      });
      if (!(await this.writing)) return false;
    }
    return true;
  }

  async discard() {
    if (!(await this.flush()) || this.status === "conflict") return false;
    return this.save([]);
  }

  prepared(revision: number, consumed?: boolean) {
    this.revision = revision;
    if (consumed === false) this.change("conflict");
    if (consumed) {
      this.token = null;
      this.change("idle");
    }
  }
}
