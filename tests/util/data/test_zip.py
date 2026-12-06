# -*- coding: utf-8 -*-
import io
import json
import zipfile

from patzilla.util.data.zip import zip_multi


def read_zip(payload):
    archive = zipfile.ZipFile(io.BytesIO(payload))
    return archive, {name: archive.read(name) for name in archive.namelist()}


def test_zip_multi_contains_report_and_results():
    multi = {
        "report": {"delivered": 2, "missing": 0},
        "results": [
            {"filename": "documents/EP666666.pdf", "payload": b"%PDF-one"},
            {"filename": "documents/EP666667.pdf", "payload": b"%PDF-two"},
        ],
    }

    archive, contents = read_zip(zip_multi(multi))

    assert set(contents) == {"@report.json", "documents/EP666666.pdf", "documents/EP666667.pdf"}
    assert json.loads(contents["@report.json"]) == {"delivered": 2, "missing": 0}
    assert contents["documents/EP666666.pdf"] == b"%PDF-one"
    assert contents["documents/EP666667.pdf"] == b"%PDF-two"

    for info in archive.infolist():
        assert info.compress_type == zipfile.ZIP_STORED
        assert info.external_attr == (0o644 << 16)


def test_zip_multi_without_results():
    _, contents = read_zip(zip_multi({"report": {}, "results": []}))
    assert list(contents) == ["@report.json"]
    assert json.loads(contents["@report.json"]) == {}
