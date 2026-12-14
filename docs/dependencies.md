# Dependency maintenance

Run these commands from the repository root. Keep recordings and generated studios outside the checkout. The Python floor is 3.12. The default runtime uses NumPy and SciPy. Ruff and ty are in the dev group.

## Reproduce a session

Use `uv run --locked --no-dev` for a session. Record the Git commit, Python patch version and the digest of `uv.lock` alongside the decision snapshot. Preserve the exact tools used to approve a session until delivery is complete. A library update can change detection and rounding. If hashes change, investigate and recheck the affected windows before accepting a new render.

If uv is unavailable, create a virtual environment with Python 3.12 or newer, then run `python -m pip install --require-hashes -r requirements.txt`. This generated export includes the default runtime only. Use `python scripts/demo.py ../drum-demo` in that environment.

## Optional audio formats

The default reader handles little-endian RIFF WAV and WAVEX with PCM 8, 16, 24 or 32 bits and IEEE float 32 or 64 bits. The writer emits PCM16 previews and PCM24 dry stems. The dry delivery path validates the microphone layout separately. Re-export compressed WAV, RF64 and unsupported containers as ordinary WAV before use.

Some SoundFile wheels include [libsndfile](https://github.com/bastibe/python-soundfile#libsndfile). Check the actual native version and [open advisories](https://security-tracker.debian.org/tracker/source-package/libsndfile). A clean Python package audit cannot clear native libraries bundled in wheels. The macOS arm64 SoundFile 0.14.0 wheel tested with this project reported libsndfile 1.2.2. Keep untrusted files out of both scanning and playback.

For trusted AIFF, FLAC or other formats supported by the installed decoder, run only the commands that need it in isolated environments. Review the generated mapping between scan and pack.

```sh
uv run --isolated --locked --no-dev --extra formats python -c "import soundfile as sf; print(sf.__libsndfile_version__)"
uv run --isolated --locked --no-dev --extra formats assets/player/stems.py scan /path/to/exports /path/to/mapping.json
uv run --isolated --locked --no-dev --extra formats assets/player/stems.py pack /path/to/mapping.json /path/to/studio
```

Isolation here keeps extra packages out of the normal project environment. It provides no security boundary for decoding untrusted files. The player itself uses PCM WAV previews and needs no codec package. Use `make check-formats` to run generated AIFF and FLAC tests and check PCM16 and PCM24 against SoundFile in a temporary environment.

## Check and update

| Command | Effect |
| --- | --- |
| `make check` | Verify the lockfile, hashed pip export, lint, format, types and tests |
| `make audit` | Query the registry for newer releases and audit the lock, including optional and dev packages |
| `make update` | Refresh stable releases within the declared ranges, audit, regenerate the export and run checks |
| `make export` | Regenerate the default pip requirements after a reviewed lockfile change |

Use a clean working tree for upgrades. Review the diff before committing. The update command stops on failure and leaves changes available for inspection. It never commits, pushes or merges. If a security fix is outside the declared range, review the upstream change and revise the bounds deliberately. Keep uv and the Python interpreter patched separately.

The project disables prereleases. [uv audit](https://docs.astral.sh/uv/reference/cli/#uv-audit) checks known package advisories and requires a network connection. Repeat it before a release. The absence of a report does not guarantee the absence of vulnerabilities.

## Weekly review option

[GitHub Dependabot](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-version-updates) can propose uv updates. The following example is inactive in this repository. A maintainer can opt in by putting it in `.github/dependabot.yml` on the default branch.

```yaml
version: 2
updates:
  - package-ecosystem: "uv"
    directory: "/"
    schedule:
      interval: "weekly"
      day: "monday"
    open-pull-requests-limit: 3
```

For each proposal, review `pyproject.toml` and `uv.lock`, run `make audit`, regenerate the pip export with `make export`, then run `make check` and `make check-formats`. Include an updated export if it changed. Check the [supported package managers](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#package-ecosystem) for lockfile compatibility. [Security alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependabot-yml-file) are a separate repository setting.
