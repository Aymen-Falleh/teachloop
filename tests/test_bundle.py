import base64
import io
import json
import re
import zipfile

import pytest

from kaggle_jobs.bundle import build


def test_bundle_is_private_and_contains_only_project_code(tmp_path):
    build("first_result", "someone", tmp_path)
    metadata = json.loads((tmp_path / "kernel-metadata.json").read_text())
    assert metadata["is_private"] == "true"
    script = (tmp_path / "job.py").read_text()
    compile(script, "job.py", "exec")
    payload = re.search(r'b64decode\("([^"]+)"', script).group(1)
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(payload))).namelist()
    assert "trainer/losses.py" in names
    assert "tasks/email_json/heldout.jsonl" in names
    assert {name.split("/")[0] for name in names} == {
        "backend", "trainer", "evaluation", "tasks", "kaggle_jobs",
    }  # fmt: skip


def test_unknown_job_is_refused(tmp_path):
    with pytest.raises(ValueError):
        build("nope", "someone", tmp_path)
