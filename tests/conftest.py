import hashlib
import json
import os
from pathlib import Path
from shutil import copytree, ignore_patterns
from urllib.parse import parse_qs, urlsplit

import pytest

from ngram_dynamics import fetch
import temporal_rank
import usage_frequency as usage


@pytest.fixture
def isolated_rank_env(tmp_path):
    package = Path(temporal_rank.__file__).parent
    module_root = tmp_path / "modules"
    copytree(package, module_root / "temporal_rank", ignore=ignore_patterns("__pycache__"))
    return dict(os.environ, PYTHONPATH=str(module_root))


@pytest.fixture
def exported_run(tmp_path, monkeypatch):
    values = {
        "the": [.01, .01, .01], "overcorrection": [0, 1e-40, .3],
        "over - correction": [.2, 2e-40, .2], "over correction": [.1, 3e-40, .1],
        "over-correction": [.9, .9, .9], "filmmaker": [.3, .4, .3], "film maker": [.1, .2, .1],
        "word": [.8, .8, .8],
    }

    class LocalTransport:
        def get(self, url):
            params = parse_qs(urlsplit(url).query)
            labels = [expression.strip("[]") for expression in params["content"][0].split(",")]
            raw = json.dumps([dict(ngram=label, type="NGRAM", timeseries=values[label])
                              for label in labels if label in values]).encode()
            return raw, dict(url=url, sha256=hashlib.sha256(raw).hexdigest(), utc="2026-01-01T00:00:00Z",
                             cached=False, attempts=1)

    output = tmp_path / "viewer"
    fetch(output, families=["over+correction", "film+maker"], terms=["word"],
          start_year=2000, end_year=2002, transport=LocalTransport())

    def no_network(*args, **kwargs):
        pytest.fail("The Viewer bridge attempted acquisition")

    monkeypatch.setattr(usage.Transport, "get", no_network)
    return output
