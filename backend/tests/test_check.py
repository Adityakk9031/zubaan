from zubaan import check


def test_db_url_warnings():
    direct = check._mask_db_url("postgresql://postgres:secret@db.abcd.supabase.co:5432/postgres")
    assert "DIRECT host" in direct["warning"] and "secret" not in str(direct)
    pooler = check._mask_db_url("postgresql://postgres.abcd:secret@aws-1-ap-south-1.pooler.supabase.com:5432/postgres")
    assert "warning" not in pooler and pooler["user"] == "postgres.abcd" and "secret" not in str(pooler)
    wrong_user = check._mask_db_url("postgresql://postgres:secret@aws-1-ap-south-1.pooler.supabase.com:5432/postgres")
    assert "postgres.<project-ref>" in wrong_user["warning"]
    assert check._mask_db_url("") == {"set": False}


def test_hints_for_common_failures():
    assert "Session pooler" in check._hint("OperationalError: connection failed: Network is unreachable")
    assert "password" in check._hint('FATAL: password authentication failed for user "postgres"')
    assert "API key" in check._hint("RuntimeError: Sarvam TTS failed (403): invalid_api_key_error")
    assert check._hint("something else entirely") is None


def test_step_never_raises():
    def boom():
        raise RuntimeError("Sarvam STT failed (403): invalid_api_key_error")
    r = check._step("sarvam_stt", boom)
    assert r["ok"] is False and "403" in r["error"] and r["hint"] and r["ms"] >= 0


def test_run_all_with_nothing_configured_reports_every_problem():
    # test env: MOCK=true and no DATABASE_URL -> nothing passes, but it returns a full report
    report = check.run_all()
    by = {c["name"]: c for c in report["checks"]}
    assert report["ok"] is False and list(by) == [n for n, _ in check.CHECKS]
    assert "DATABASE_URL is not set" in by["config"]["error"]
    assert not by["database"]["ok"] and "DATABASE_URL" in by["database"]["hint"]
    assert "MOCK=true" in by["sarvam_tts"]["error"]
