"""Exercise the pinned MK Slicer 3.22 gate on PCM, without REAPER or host FFT."""

import argparse
import hashlib
import io
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

SHA256 = "c17b1e67d0c8ec271acf1966886ac16b460fa4800bf579480b5a66a463fb4f55"

# Only text from the reviewed blob enters the restricted environment.
# Zero-pad a mono selection at time zero with unit take/item gain.
RUNNER = r"""
local n,rate,fixed = io.read("l"):match("^(%d+) (%d+) (%d)$")
local code,pcm = io.read(tonumber(n)),io.read("a")
local data = {}
rate=tonumber(rate)
for i=1,#pcm,8 do data[#data+1]=string.unpack("<d",pcm,i) end
local function one() return 1 end
local function read(_,sr,nch,at,count,buf)
    assert(sr==rate and nch==1)
    local first=math.floor(at*sr+0.5)
    for i=1,count do buf[i]=data[first+i] or 0 end
    return 1
end
local r={
    GetMediaItemTake_Item=one, CreateTakeAudioAccessor=one,
    GetAudioAccessorStartTime=function() return 0 end,
    GetAudioAccessorEndTime=function() return #data/rate end,
    GetMediaItemTake_Source=one, GetMediaSourceNumChannels=one,
    GetMediaSourceSampleRate=function() return rate end,
    GetAudioAccessorSamples=read, DestroyAudioAccessor=one,
    GetMediaItemTakeInfo_Value=one, GetMediaItemInfo_Value=one,
    new_array=function() return {clear=one} end,
}
local env={srate=rate, r=r, tk=1, Take_Check=0, fixed=fixed=="1",
    logx=math.log, floor=math.floor, ceil=math.ceil, exp=math.exp,
    min=math.min, max=math.max, huge=math.huge, abs=math.abs, sqrt=math.sqrt,
    string={sub=string.sub,find=string.find}, table={sort=table.sort},
    Wave={out_buf=data,selSamples=#data}, Gate_Gl={}, collectgarbage=collectgarbage}
local points=assert(load(code,"gate","t",env))()
for i=1,#points,2 do io.write(string.format("%.17g\n",points[i]/rate)) end
"""


def gate_source(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Expected the reviewed MK Slicer 3.22 source")
    lines = raw.decode().split("\n")

    def section(first, last):
        return "\n".join(lines[first - 1 : last])

    return f"""
    {section(4736, 4736)}
    if not fixed then
        {section(2113, 2236)}
    else
        {section(2240, 2241)}
    end
    local Fltr_Gain={{norm_val=out_gain}}
    local Gate_Thresh={{norm_val=readrms}}
    local Gate_Sensitivity={{norm_val=0.63}}
    local Gate_Retrig={{norm_val=0.1703}}
    local Gate_ReducePoints={{norm_val=1}}
    local Offset_Sld={{norm_val=0.5}}
    local VeloMode={{norm_val=1}}
    local self=Fltr_Gain
    {section(5189, 5189)}
    self=Gate_Thresh
    {section(5227, 5227)}
    self=Gate_Sensitivity
    {section(5240, 5240)}
    self=Gate_Retrig
    {section(5250, 5251)}
    self=Offset_Sld
    {section(5290, 5290)}
    {section(5304, 5304)}
    for i=1,Wave.selSamples do Wave.out_buf[i]=Wave.out_buf[i]*(2*block_size) end
    {section(7291, 7446)}
    Gate_Gl:Apply_toFiltered()
    return Gate_Gl.Res_Points
    """.encode()


def detect(lua_source, x, rate, *, fixed=False):
    """Seconds at Res_Points, retaining the upstream offset correction."""
    code = gate_source(lua_source)
    samples = np.asarray(x, dtype="<f8")
    if (
        not isinstance(rate, (int, np.integer))
        or not 22050 <= rate <= 48000
        or rate % 10
    ):
        raise ValueError("Expected 22.05–48 kHz with whole 100 ms blocks")
    if (
        samples.ndim != 1
        or not 0 < len(samples) <= 300 * rate
        or not np.isfinite(samples).all()
    ):
        raise ValueError("Expected finite mono audio up to 300 s")
    header = f"{len(code)} {rate} {int(fixed)}\n".encode()
    result = subprocess.run(
        ["lua", "-E", "-e", RUNNER],
        input=header + code + samples.tobytes(),
        stdout=subprocess.PIPE,
        timeout=90,
        check=True,
    )
    return [float(t) for t in result.stdout.splitlines()]


def compare(source, root, tmp):
    from reabeat import RATE, mono
    from reabeat_compare import takes
    from snare_decay import generate

    from analyze import events
    from evaluate_onsets import metrics
    from performance_analysis import _measure
    from studio import audio_io

    generate(tmp)
    rows = defaultdict(list)

    def cases():
        yield from takes(root, tmp)
        for decay, _, path, truth in json.loads((tmp / "items.json").read_text()):
            yield f"snare-{decay}", Path(path).read_bytes(), 100, truth

    for voice, wav, bpm, truth in cases():
        x, rate = audio_io.read(io.BytesIO(wav), always_2d=True)
        assert x.shape[1] == 1
        for mode, hz in (("matched", RATE), ("native", rate)):
            path = tmp / "guide.wav"
            if mode == "matched":
                audio_io.write(path, mono(x[:, 0], rate), hz, subtype="PCM_24")
            else:
                path.write_bytes(wav)
            guide, sr = audio_io.read(path, always_2d=True)
            assert sr == hz
            for fixed in (False, True):
                y = detect(source, guide[:, 0], sr, fixed=fixed)
                rows[voice, mode, "fixed" if fixed else "adaptive"].append((truth, y))
            if voice.startswith("snare"):
                rows[voice, mode, "normal"].append(
                    (truth, [t for t, _ in events(path, "snare")])
                )
            else:
                for style in ("finger",) if voice == "bass" else ("picked", "strum"):
                    pts, _, _ = _measure(path, bpm, None, voice, style)
                    rows[voice, mode, style].append((truth, [p / sr for p in pts]))
    print("voice rate method takes labels found F1@2 @5 @10 @30 precision@5 recall@5")
    for key, pairs in sorted(rows.items()):
        five = metrics(pairs, 5)
        print(
            *key,
            len(pairs),
            sum(len(t) for t, _ in pairs),
            sum(len(f) for _, f in pairs),
            *(
                round(v, 5) if v is not None else None
                for v in (
                    *(metrics(pairs, t)["f1"] for t in (2, 5, 10, 30)),
                    five["precision"],
                    five["recall"],
                )
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--idmt", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        compare(args.source, args.idmt, Path(d))
