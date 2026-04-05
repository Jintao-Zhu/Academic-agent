"""Paper Upload API 测试"""


def test_upload_pdf(client, project_id, dummy_pdf):
    with open(dummy_pdf, "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("test.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200
    assert r.json()["status"] == "uploaded"
    assert r.json()["source_type"] == "upload"


def test_upload_non_pdf_rejected(client, project_id, tmp_path):
    txt = tmp_path / "test.txt"
    txt.write_text("not a pdf")
    with open(str(txt), "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("test.txt", f, "text/plain")},
        )
    assert r.status_code == 400


def test_upload_empty_pdf_rejected(client, project_id, tmp_path):
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    with open(str(empty), "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("empty.pdf", f, "application/pdf")},
        )
    assert r.status_code == 400


def test_upload_invalid_pdf_rejected(client, project_id, tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf at all")
    with open(str(bad), "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": project_id},
            files={"file": ("bad.pdf", f, "application/pdf")},
        )
    assert r.status_code == 400


def test_upload_to_nonexistent_project(client, dummy_pdf):
    with open(dummy_pdf, "rb") as f:
        r = client.post(
            "/api/papers/upload",
            data={"project_id": 99999},
            files={"file": ("test.pdf", f, "application/pdf")},
        )
    assert r.status_code == 404


def test_delete_paper(client, uploaded_paper):
    paper_id = uploaded_paper["id"]
    r = client.delete(f"/api/papers/{paper_id}")
    assert r.status_code == 200
    assert r.json()["success"] is True

    r2 = client.get(f"/api/papers/{paper_id}")
    assert r2.status_code == 404


def test_delete_nonexistent_paper(client):
    r = client.delete("/api/papers/99999")
    assert r.status_code == 404
