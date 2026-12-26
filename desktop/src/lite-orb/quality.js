// Edge cap, idle, active, compact. Keep small controls cheap on fast screens.
const tiers = [
    [256, 10, 24, 12],
    [512, 12, 30, 20],
    [1024, 15, 60, 24],
    [1536, 20, 120, 30],
];
const caps = { eco: 0, balanced: 1, auto: 2, performance: 3, cinematic: 3 };
const clamp = (n, max) => Number.isFinite(n) ? Math.min(max, Math.max(1, n)) : max;
export class Budget {
    hz = 60;
    level = 1;
    max = 2;
    start = 0;
    frames = 0;
    late = 0;
    stable = 0;
    config = {};
    constructor(options = {}) {
        this.configure(options);
    }
    configure(options) {
        this.config = options;
        this.max = caps[options.quality ?? "auto"] ?? 2;
        this.level = this.max === 2 ? 1 : this.max;
        this.reset();
    }
    reset() {
        this.frames = this.late = this.stable = 0;
    }
    calibrate(samples) {
        const valid = samples
            .filter((ms) => ms >= 3 && ms <= 100)
            .sort((a, b) => a - b);
        if (valid.length < 5)
            return;
        // Lower quartile avoids isolated missed frames in a short rAF burst.
        const measured = 1000 / valid[Math.floor(valid.length / 4)];
        // Coarse browser timers can report a 60 Hz screen as 62.5 Hz.
        const known = [24, 30, 48, 60, 72, 75, 90, 100, 120, 144, 165, 180, 240];
        const nearest = known.reduce((a, b) => Math.abs(a - measured) < Math.abs(b - measured) ? a : b);
        this.hz =
            Math.abs(nearest - measured) / nearest < 0.05
                ? nearest
                : Math.round(measured);
        this.reset();
    }
    fps(pace) {
        const target = Math.min(this.config.quality === "cinematic" ? 60 : 120, this.config.maxFPS ?? 120, tiers[this.level][pace === "idle" ? 1 : pace === "compact" ? 3 : 2]);
        return this.hz / Math.ceil(this.hz / clamp(target, 120));
    }
    size(css, dpr) {
        const edge = Math.round(css * Math.min(dpr, 3));
        return Math.min(edge, this.config.quality === "performance" ? 1024 : 1536, tiers[this.level][0], Math.floor(clamp(this.config.maxResolution ?? 1536, 1536)));
    }
    // Measure presented callback delays, never block the GPU to obtain a timing.
    sample(now, delay, period, pace) {
        if (!this.frames)
            this.start = now;
        this.frames++;
        if (delay > Math.max(800 / this.hz, period * 0.4))
            this.late++;
        if (now - this.start < 1000 || this.frames < 6)
            return false;
        const rate = this.late / this.frames;
        this.frames = this.late = 0;
        const before = this.level;
        const ceiling = pace === "compact" ? Math.min(1, this.max) : this.max;
        if (rate >= 0.2)
            this.level = Math.max(0, this.level - 1);
        this.stable = rate <= 0.05 ? this.stable + 1 : 0;
        if (this.stable >= 5 && this.level < ceiling)
            this.level++;
        if (before !== this.level)
            this.reset();
        return before !== this.level;
    }
}
