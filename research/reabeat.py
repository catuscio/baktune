"""Run the reviewed detector only from a user-provided, pinned Lua source."""

import hashlib
import math
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

SHA256 = "dcaa599d0b099137e748b206b7eaf183a726e478bed5a4ebbf0e65699c38de9c"
RATE = 22050
# Constant tables, state, utility functions, FFT, refinement, detection,
# PCM analysis, and guide aggregation. Exclude all project and UI code.
RANGES = (
    (12, 137),
    (164, 256),
    (508, 511),
    (519, 525),
    (687, 691),
    (745, 836),
    (866, 959),
    (1173, 2215),
)

# The Lua text is passed via stdin followed by mono little-endian samples.
# The detector chunk receives no file, network, OS, debug or module loader API.
RUNNER = r"""
local code = assert(io.read(tonumber(io.read("l"))))
local pcm = io.read("a")
local duration = math.min(300, (#pcm / 8 + 0.001) / 22050)
local function zero() return 0 end
local function one() return 1 end
local function nop() end
local function finish() return duration end
local function read(_, rate, channels, time, count, buffer)
    assert(rate == 22050 and channels == 1)
    local pos = math.floor(time * rate + 0.5) * 8 + 1
    for i = 1, count do
        buffer[i], pos = string.unpack("<d", pcm, pos)
    end
    return 1
end
local host = {
    time_precise=zero, GetMediaItemInfo_Value=zero, GetMediaItemTake_Source=one,
    GetMediaSourceNumChannels=one, CreateTakeAudioAccessor=one,
    GetAudioAccessorStartTime=zero, GetAudioAccessorEndTime=finish,
    DestroyAudioAccessor=nop, GetAudioAccessorSamples=read,
    new_array=function() return {} end
}
local env = {math=math, table=table, ipairs=ipairs, pairs=pairs, tostring=tostring,
    reaper=host, make_cache_key=one, benchmark_add_record=nop,
    update_conform_preview=nop, invalidate_arrange_preview_overlay=nop,
    duration=duration, assert=assert}
local detect = assert(load(code, "detector", "t", env))
local markers = detect()
for _,m in ipairs(markers) do
    io.write(string.format("%.17g %.17g %d\n",m.original_time,m.cut_time,m.enabled and 1 or 0))
end
"""
INVOKE = """
state.duration = duration
state.item_end = duration
state.targets = {{guide=true, weight=1, name='mono', filter_enabled=false}}
state.guide_analyses = {assert(analyze_take_range(1,1,0,duration),state.status)}
assert(rebuild_combined_guide_analysis(),state.status)
return state.markers
"""


def mono(x, rate):
    """Convert to the upstream detector's fixed analysis rate."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 1 or not np.isfinite(x).all() or not (0 < len(x) <= 300 * rate):
        raise ValueError("Expected up to 300 s of finite mono samples")
    common = math.gcd(rate, RATE)
    return resample_poly(x, RATE // common, rate // common)


def markers(lua_source, x, rate):
    """Return refined seconds, cut seconds and default enablement per marker."""
    source = Path(lua_source).read_bytes()
    if hashlib.sha256(source).hexdigest() != SHA256:
        raise ValueError("Expected the pinned 0.9.1 source")
    lines = source.splitlines()
    code = (
        b"\n".join(line for start, end in RANGES for line in lines[start - 1 : end])
        + INVOKE.encode()
    )
    payload = (
        str(len(code)).encode() + b"\n" + code + mono(x, rate).astype("<f8").tobytes()
    )
    result = subprocess.run(
        ["lua", "-E", "-e", RUNNER],
        input=payload,
        stdout=subprocess.PIPE,
        check=True,
        timeout=180,
    )
    return [
        (float(a), float(b), e == b"1")
        for a, b, e in (line.split() for line in result.stdout.splitlines())
    ]


def detect(lua_source, x, rate):
    """Enabled, refined attack times in seconds."""
    return sorted(a for a, _, enabled in markers(lua_source, x, rate) if enabled)
