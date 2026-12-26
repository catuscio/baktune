import { type OrbPalette } from "./palettes.js";
import { type Options } from "./quality.js";
export * from "./palettes.js";
export type { Options, Quality } from "./quality.js";
export type OrbMode = "compact" | "ready" | "interrupted";
export interface OrbOptions extends Options {
    palette?: OrbPalette;
    mode?: OrbMode;
    covered?: boolean;
    working?: boolean;
    /** Optional normalized signal, read only while drawing. */
    energy?: (() => number) | null;
    /** Bind multiple orbs to one WebGL context. Chosen at mount time. */
    shared?: boolean;
}
export declare function attachOrb(canvas: HTMLCanvasElement, initial?: OrbOptions): {
    update(options: Omit<OrbOptions, "shared">): void;
    stats: () => {
        fps: number;
        size: number;
        hz: number;
        level: number;
        renderer: string;
    };
    destroy(): void;
};
export declare function createOrb(host: HTMLElement, options?: OrbOptions): {
    update(next: Omit<OrbOptions, "shared">): void;
    stats: () => {
        fps: number;
        size: number;
        hz: number;
        level: number;
        renderer: string;
    };
    destroy(): void;
};
