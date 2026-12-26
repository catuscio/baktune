export type Quality = "auto" | "eco" | "balanced" | "performance" | "cinematic";
export type Pace = "idle" | "active" | "compact";
export interface Options {
    quality?: Quality;
    maxFPS?: number;
    maxResolution?: number;
}
export declare class Budget {
    hz: number;
    level: number;
    private max;
    private start;
    private frames;
    private late;
    private stable;
    private config;
    constructor(options?: Options);
    configure(options: Options): void;
    reset(): void;
    calibrate(samples: number[]): void;
    fps(pace: Pace): number;
    size(css: number, dpr: number): number;
    sample(now: number, delay: number, period: number, pace: Pace): boolean;
}
