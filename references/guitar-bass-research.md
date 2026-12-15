# Guitar and bass timing research

A field guide for listening tests and future skill design. The proposed checks below are design recommendations. They do not describe features already shipped. Source types matter. Listening experiments describe specific stimuli, manuals describe tools, and practitioner reports suggest things to audition. Video references use the published descriptions and chapters.

## Decide what the beat means

In a controlled [study of 21 guitarists and 21 bassists](https://pubmed.ncbi.nlm.nih.gov/32113267/), guitar duration and brightness and bass intensity varied with instructed timing. A change in feel may survive moving the waveform. [Compound-sound timing research](https://pubmed.ncbi.nlm.nih.gov/42301156/) distinguishes acoustic onset from the moment listeners locate the beat. A [simple drum-pattern study](https://journals.sagepub.com/doi/10.1177/1029864913486793) also found that an accurate grid could win. Neither a fixed offset nor deliberately adding randomness generalizes to every part.

1. Establish the intended subdivision, swing, pickup, accents, rests, first landing and who leads the passage. Ask the player to sing the rhythm. Keep accent count, pitched notes, string contacts and detected peaks separate.
2. Select an approved reference and a comparable natural repeat. Match musical roles and keep event order. Leave an event unmatched if the reference rests, plays a different subdivision or has two plausible partners.
3. Measure candidate attack minus reference in milliseconds. Report the beat fraction, neighboring intervals, note endings and local median for comparable strokes. Flag departures for listening. A small sample, an ambiguous start or a missing reference lowers confidence.
4. Audition the source, a small phrase shift, then a local repair only if the whole phrase cannot solve it. Preserve the reference while testing. If the timing feels wrong only in context, investigate masking, release and accent before moving again.

## Map performances before editing

| Relationship | Default action | Check |
| --- | --- | --- |
| One performance through DI, amp, reamp or multiple mics | Share source coordinates and fades after validating sync | Compare the original inter-channel lag, polarity and combined tone before and after |
| Stereo print | Use one map across channels | Check mono, channel balance and any moving effects |
| Independently played doubles | Compare shared accents and stops, keep separate edit maps | Listen for a split attack, width loss, uneven muting or a new flam |
| Harmony, counterline or lead over chords | Mark only intended coincidences | Preserve pickups, voice leading and deliberate offsets |
| Printed delay or reverb | Identify repeats and tails before counting | Hold edits that repeat a delay tap or interrupt a tail |
| Unknown or composite stem | Request a take map or isolate for listening | Do not infer shared capture from similar filenames or correlation alone |

[Sound On Sound on mic and DI](https://www.soundonsound.com/techniques/matching-phase-mic-di-signals) explains the path delay. Preserve an existing relationship during a timing pass. Any polarity change or compensation is a separate audible decision. [Apple's grouped drum workflow](https://support.apple.com/en-is/102087) illustrates shared edits for one performance. Its drum settings do not automatically apply to guitars.

## Guitar listening guide

| Passage | Listen for | First experiment |
| --- | --- | --- |
| High-gain riff or palm mute | Pick scrape, pitched attack, low thump, choke and next rest | Compare clean DI to processed attack. Protect the lead-in. Move the hit and its mute together |
| Strummed chords | First string, sweep, accent and upstroke versus downstroke | Compare strokes of the same direction. Keep the string spread intact |
| Arpeggio | Bass note, top melody, inter-string rhythm and overlap | Choose the leading voice. Preserve sustained strings across the next pick |
| Bend or vibrato | Initial attack, time reaching pitch and return | Keep the contour together. Avoid counting every pitch oscillation |
| Hammer-on, pull-off, slide | A pitch change without a new pick, slide arrival or release | Record internal note landmarks separately. A legato note may still carry a rhythmic accent |
| Fast alternate picking | Weak strokes missing between strong ones | Compare expected count with slow listening. Test the shortest intended spacing against detector limits |
| Doubled rhythm part | Common start and stop, one-sided rush or late chord change | Compare both sides, center mono, then the full band. Move the smallest offending phrase on one take only |

[Strumming research](https://musica.ufmg.br/lapis/wp-content/uploads/sites/9/2019/04/Freire-et-al-smc2018.pdf#page=5) measured spread across strings on nylon guitar. Use the concept cautiously for electric parts. [Technique recognition research](https://pmc.ncbi.nlm.nih.gov/articles/PMC10698518/) motivates keeping articulation labels provisional. [Engineers discussing pick scrape versus pitch](https://www.reddit.com/r/audioengineering/comments/1uo7qos/when_editing_di_metal_guitars_what_exactly_do_you/) disagree about where to put the grid. Use that disagreement as an A/B prompt. See also [double tracking](https://www.soundonsound.com/techniques/doubling-thicker-sounds) and [clean doubles in practice](https://www.reddit.com/r/audioengineering/comments/1myzm7d).

## Bass listening guide

| Passage | Listen for | First experiment |
| --- | --- | --- |
| Unison with kick | Finger or pick contact, low note rise, kick attack and low tail | Compare the attack and the perceived body separately. Use neighboring good unisons as the reference |
| Anticipation, tie or displaced accent | Bass crossing a downbeat without rearticulation | Leave unmatched kicks alone. Check the next shared landing |
| Repeated eighths or sixteenths | Alternating fingers, accent cycle, mute position and silence before the next note | Compare release and gap before shifting attacks |
| Slap, pop and ghost note | Percussive contact versus pitched note, intentional dead strokes | Annotate separate roles. Do not drop quiet notes or match every click to a kick |
| Slide, hammer-on, sustained low note | Departure, destination, pitch continuity and decay | Move the whole gesture first. Avoid a splice inside a moving pitch |
| Double kick against a slower bass figure | Unmatched drum hits and one sustained bass note | Enforce one-to-one matching only for intended unisons |

[Kick and bass alignment](https://www.soundonsound.com/techniques/aligning-kick-bass-parts) describes a bounded matching approach and its limits with complex parts. [TalkingBass](https://www.talkingbass.net/not-simple-simple-bass-line/) demonstrates how cutoffs and rests shape the line. [TalkBass players](https://www.talkbass.com/threads/help-my-playing-sounds-rushed.457641/) describe different ways to hear rushing. Kick and bass are distinct performances. Maximizing waveform correlation between them is not a timing target.

## Choose an edit and check both joins

1. Start with a copy. If the handles are genuinely quiet on every linked channel, move the phrase without stretching. Protect the pre-attack and the previous note's release. Moving later needs a gap solution. Moving earlier can remove useful audio.
2. On periodic audio inspect waveform direction and overlap across several cycles. A 41.2 Hz tone takes about 24.3 ms per cycle. This is a scale for inspection, not a fade preset. A zero crossing alone cannot guarantee matching slopes. [WaveLab wave matching](https://www.steinberg.help/r/wavelab-pro/13.0/en/wavelab/topics/audio_montage/audio_montage_wave_matching_window_r.html) illustrates searching nearby for a compatible splice. Reject any search result that moves the intended attack.
3. Compare complementary equal-gain fades on similar in-phase signals and equal-power fades on unrelated material. Check the sum for a bump or hollow spot in either case. See [Avid fade settings](https://apps.avid.com/ProToolsHelp/versioncurrent/enu/Content/Pro%20Tools%20Reference%20Guide/Part5_Editing/Fade_Dialogs.htm) and [engineers discussing stubborn pops](https://gearspace.com/threads/cross-fading-without-pops-why-isnt-always-a-sure-thing.527144/). If a safe join is unavailable, extend the phrase, compare a restrained stretch, or leave it alone.
4. For Logic, audition [Monophonic and its percussive option for isolated plucked notes, Polyphonic for chords](https://support.apple.com/en-az/guide/logicpro/lgcpa77a4a3f/10.7/mac/11.0). Place [bounding Flex markers](https://support.apple.com/en-am/guide/logicpro/lgcpdca9f4c5/mac) around stable neighbors. Check smearing, pitch flutter, doubled attacks, shortened sustain and altered noise. Avoid assuming an algorithm suits every part because of the instrument name.
5. Compare at equal monitoring gain with the original path and unchanged backing. Listen through the preceding beat and the next landing, first in context, then isolated, then in mono and stereo. Verify sample count, edit boundaries, outside-window identity, relative channel delay, new overloads and low-frequency dips. Measurements trigger review. They cannot certify subjective quality.

## Implementation priorities

- **First** — record take relationships, reference roles, expected accents, locks and uncertainty. Show raw detector candidates separately from reviewed markers. Allow missing notes and reject accidental many-to-one matches.
- **Next** — track pick/contact, pitched onset, peak, note ending and following gap independently. Report signed differences against the reference and a natural repeat. Avoid gain edits to compensate for perceived timing.
- **Then** — compare release-aware edits with whole-phrase moves. Score both joins across all linked channels. Keep timing-only, note-length and tonal experiments separate.
- **Evaluation** — test synthetic opposite-polarity pairs, delayed mics, independent doubles, missing kicks, pickup notes, ringing chords, quiet ghosts, slides and low sine splices. Measure missed or extra markers, wrong matches, timing error and release error separately. Include unchanged controls and blinded listening choices.

The [review implementation](strings.md) now supports manual landmarks, linked audio, adjustable subdivisions and local edit plans. See [measured limitations](../docs/verification.md#onset-evaluation).

### Material for evaluation and viewing

- [Fraunhofer guitar](https://www.idmt.fraunhofer.de/en/publications/datasets/guitar.html), [bass techniques](https://www.idmt.fraunhofer.de/en/publications/datasets/bass.html) and [annotated bass lines](https://www.idmt.fraunhofer.de/en/publications/datasets/bass_lines.html) offer external evaluation material. Review each license before use. Keep external recordings out of the public repository and generate synthetic fixtures for CI.
- [Dr. Mike Trubetskov](https://www.youtube.com/watch?v=BkwRJphh4qg) — DI and grid at 07:25, fades at 09:55, doubles at 12:25.
- [Full band editing](https://www.youtube.com/watch?v=rV25fXFzBp0) — bass Elastic Audio chapter at 14:23.
- [Guitar edit walkthrough](https://www.youtube.com/watch?v=9zdLafpc4us) — compare the bass approach at 06:05 with the guitar workflow.
- [Joe Gilder](https://www.youtube.com/watch?v=tBE0Y8fQ3yE) — automated quantization as a comparison condition.
