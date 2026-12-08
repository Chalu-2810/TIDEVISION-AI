import http.server
import json
import threading

import pytest

from src import config as C
from src.data import ingestion as ing
from src.data.errors import DataLoadError
from src.data.pipeline import run_pipeline
from src.data.provenance import load_source_registry, write_provenance


def test_load_raw_missing_file(tmp_path):
    with pytest.raises(DataLoadError, match="not found"):
        ing.load_raw(tmp_path / "x.csv")


def test_load_raw_empty_and_bad_columns(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("")
    with pytest.raises(DataLoadError):
        ing.load_raw(p)
    p.write_text("A,B\n1,2\n")
    with pytest.raises(DataLoadError, match="Missing required"):
        ing.load_raw(p)


def test_sha256_stable(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes(b"abc")
    assert ing.file_sha256(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_download_refuses_plain_http_remote(tmp_path):
    with pytest.raises(DataLoadError, match="non-https"):
        ing.download_file("http://example.com/x.csv", tmp_path / "x.csv")


def test_download_localhost_success_and_size_limit(tmp_path):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Year\n1900\n")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/f.csv"
    try:
        digest = ing.download_file(url, tmp_path / "f.csv", retries=1)
        assert (tmp_path / "f.csv").read_bytes() == b"Year\n1900\n" and len(digest) == 64
        with pytest.raises(DataLoadError, match="exceeds"):
            ing.download_file(url, tmp_path / "g.csv", max_bytes=3, retries=1)
        assert not (tmp_path / "g.csv").exists()
    finally:
        srv.shutdown()


def test_download_unavailable_keeps_existing_file(tmp_path):
    dest = tmp_path / "keep.csv"
    dest.write_text("old")
    with pytest.raises(DataLoadError, match="Could not download"):
        ing.download_file("http://127.0.0.1:9/x.csv", dest, retries=2, backoff=0, timeout=1)
    assert dest.read_text() == "old"


def test_registry_loads_and_contains_sources():
    reg = load_source_registry()
    assert {s["publisher"].split()[0] for s in reg["sources"]} >= {"CSIRO", "NOAA"}
    assert "Global mean" in reg["dataset"]["scope"]


def test_registry_missing(tmp_path):
    with pytest.raises(DataLoadError):
        load_source_registry(tmp_path / "none.json")


def test_provenance_record(pipeline, tmp_path):
    prov = pipeline.provenance
    json.dumps(prov, default=str)
    assert prov["input_file"]["rows"] == 144 and len(prov["input_file"]["sha256"]) == 64
    assert prov["calibration"]["n_used"] == 21
    out = write_provenance(prov, tmp_path / "p.json")
    assert json.loads(out.read_text())["software"]["version"] == C.VERSION


def test_pipeline_fails_loudly_without_overlap(tmp_path):
    src = C.RAW_DATA_PATH.read_text().splitlines()
    bad = [src[0]] + [ln for ln in src[1:] if int(ln.split(",")[0]) < 1993 or int(ln.split(",")[0]) > 2013]
    p = tmp_path / "bad.csv"
    p.write_text("\n".join(bad))
    with pytest.raises(Exception, match="overlapping|refusing|gap|Calibration"):
        run_pipeline(p)
    res = run_pipeline(p, series="csiro_only")
    assert res.calibration is None and res.calibration_error


def test_checksum_verification_matches_shipped_file_and_detects_change(tmp_path):
    from src import config as C
    from src.data.provenance import verify_dataset_checksum

    assert verify_dataset_checksum(C.RAW_DATA_PATH)["status"] == "match"
    altered = tmp_path / "x.csv"
    altered.write_bytes(C.RAW_DATA_PATH.read_bytes() + b"\n#")
    assert verify_dataset_checksum(altered)["status"] == "mismatch"
    assert verify_dataset_checksum(tmp_path / "nope.csv")["status"] == "missing_file"
    assert verify_dataset_checksum(C.RAW_DATA_PATH, registry={"dataset": {}})["status"] == "no_expected_hash"


def test_registry_keeps_unknowns_explicit():
    from src.data.provenance import load_source_registry

    v = load_source_registry()["verification_status"]
    assert v["download_url"].startswith("UNKNOWN") and v["retrieval_date"].startswith("UNKNOWN")
    assert v["licence"].startswith("UNVERIFIED")


def test_pipeline_cli_verify_only_clear_errors(tmp_path, capsys):
    from src import config as C
    from src.data import pipeline

    assert pipeline.main(["--verify-only"]) == 0
    assert "checksum match" in capsys.readouterr().out
    altered = tmp_path / "x.csv"
    altered.write_bytes(C.RAW_DATA_PATH.read_bytes() + b"\n#")
    assert pipeline.main(["--verify-only", "--raw", str(altered)]) == 1
    # a missing file must fail with a one-line message, never a traceback and never a silent substitute
    assert pipeline.main(["--raw", str(tmp_path / "missing.csv")]) == 2
    assert "ERROR:" in capsys.readouterr().err


def test_pipeline_cli_missing_registry_is_clear(tmp_path, monkeypatch, capsys):
    from src import config as C
    from src.data import pipeline, provenance

    monkeypatch.setattr(provenance, "load_source_registry", lambda *a, **k: (_ for _ in ()).throw(
        provenance.DataLoadError("Source registry not found: x")))
    assert pipeline.main(["--verify-only", "--raw", str(C.RAW_DATA_PATH)]) == 2
    assert "Source registry not found" in capsys.readouterr().err
