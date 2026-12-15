# Desktop decision protocol

Run `make check-tla` at the repository root. Use a local JDK and set
`TLA2TOOLS_JAR` to the path of your trusted tla2tools.jar. The runner also
recognizes the mise installation of http-tla2tools 1.7.4 and a mise JDK.
No Java dependency is included in the app. On a Mac with the desktop build
prerequisites installed, `make check-p0` also runs Python tests, the native
WebKit scenario and Rust tests.

[Review.tla](Review.tla) describes two sections, four possible selections
per section (including pending), independent revisit flags, one writer,
one render and delayed requests from any prior revision. [Review.cfg](Review.cfg)
bounds successful saves at four. The initial state is empty. The example
can select C, select A, render, mark the first section for review and
attempt publication. Checking again at publication must reject that render.

| Model step | Implementation boundary |
| --- | --- |
| Stage, Commit | Rust review::save holds write.lock, compares the revision and history, syncs a temporary snapshot and renames it. |
| Discard | An interrupted uncommitted save leaves the visible snapshot unchanged. Orphan cleanup is outside the model. |
| Render | Python delivery.selection rejects missing, flagged and invalid choices. Valid immutable example hashes are assumed here and tested in Python. |
| Finish | Python delivery.build checks snapshot bytes under the same advisory lock before moving files. A revision change rejects the old render even if the user switches back. |
| Stutter | Audition, read-only AI queries and reopening do not write a selection. |

The safety monitor records a violation on the transition where it occurs.
Four negative controls disable one guard per run. The runner requires the
matching counterexample for each guard. Syntax errors, missing tools or
a different invariant failure cannot count as a successful negative control.

This bounded safety check assumes cooperating writers, atomic snapshot rename
and stable sources. It does not establish liveness, hash correctness, audio
quality, crash atomicity of a multi-file delivery or equivalence to all
implementation paths. A standalone JSON file edited externally does not
share the desktop lock.

When changing persistence, cancellation, cache ownership or delivery, update
the model or add a smaller model for the new protocol. Keep a counterexample
test and a corresponding implementation regression test for each new guard.
