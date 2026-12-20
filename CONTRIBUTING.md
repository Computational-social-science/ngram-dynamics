# Contributing to Ngram Dynamics

Use Python 3.11 or later in a fresh virtual environment. Run these commands at the repository root.

```sh
python -m pip install -e ".[test]"
python -m pytest -q
```

Keep tests offline. Use synthetic inputs by default. A public example drawn from real data needs a source, retrieval date and precise reproduction steps. Use an injected transport to exercise acquisition and response verification. Keep actual requests, user caches, private text and raw responses out of issues and pull requests. When reporting a bug, include a minimal synthetic input, operating system, Python version, distribution version, command, expected result and observed result.

## Reproducing published methods

Follow the [ranking replication skill](.agents/skills/ranking-replication/SKILL.md) before changing measurement or model code. Use [the source comparison](docs/ranking-mathematics.md#checks-against-farranks) to distinguish a regression from a documented disagreement. Record the exact reference, denominator and tolerance. Retain previous failures.

## Compatibility

The distribution version is available from `importlib.metadata.version("ngram-dynamics")`. The command-line version strings identify the individual operators. A change to a response format, cache identity or rank convention needs an explicit compatibility note and a regression test. Test missing data, a tie, a measured zero and a very small positive value whenever a change affects ordering.

## Release checks

Start with a clean checkout and an empty `dist/` directory. The release goal is one installable package in which the two commands agree on exported observations. A successful build alone cannot detect accidental imports from another checkout. Test the installed wheel and its source archive in isolation.

1. Update the project version, README links, citation files, manuals and changelog. Keep the tag equal to `v` followed by the distribution version. Validate `CITATION.cff` with `cffconvert --validate`.
2. Run `python -m pip install build twine`, `python -m build` and `python -m twine check --strict dist/*`. The build produces a source archive and builds its wheel from that archive.
3. Install the wheel in a clean environment, then run `python scripts/check_release.py`. This compares the Python modules in the checkout, both archives and the installation byte for byte. It also checks import locations, version pins, citations, a known reversal and rejection of duplicate observations. Run the installed package with its test extra and check the Linux and Windows workflows. Stop on a mismatch.
4. Publish the reviewed tag as a GitHub release. Attach the wheel, the source archive and `SHA256SUMS`. Use the output format of `sha256sum *.whl *.tar.gz`, in that order, from inside the distribution directory. Keep checksum lines LF-terminated.
5. Configure [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for the project `ngram-dynamics`, GitHub owner `Computational-social-science`, repository `ngram-dynamics`, workflow `publish.yml` and environment `pypi`. Select the release tag when dispatching **Publish to PyPI**. The workflow checks published assets against the manifest and tests the wheel before requesting a short-lived publishing identity. Only the final job may request that identity.
6. Confirm PyPI lists both file hashes and test a clean installation pinned to the release. Report any platform that is still pending. Publish corrections under a new version.
