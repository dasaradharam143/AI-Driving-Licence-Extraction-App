from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Isolate test database & storage in a temp folder before importing app
TEST_DATA_DIR = Path(__file__).resolve().parent / ".test_data"
os.environ["DATA_DIR"] = str(TEST_DATA_DIR)

from app.main import app  # noqa: E402
from app.db import init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    init_db()
    yield


client = TestClient(app)


def test_health_and_security_headers():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"


def test_reject_spoofed_file_signature():
    # .png extension with non-PNG executable/text bytes must be rejected
    res = client.post(
        "/api/documents/upload",
        files={"file": ("fake.png", b"MZ\x90\x00not_a_real_png", "image/png")},
    )
    assert res.status_code == 400
    assert "signature" in res.json()["detail"].lower()


def test_reject_unsupported_extension():
    res = client.post(
        "/api/documents/upload",
        files={"file": ("script.html", b"<script>alert(1)</script>", "text/html")},
    )
    assert res.status_code == 400


def test_sample_uk_pdf_extraction_form_save_and_rag():
    # 1. Load 2-page UK driving licence sample PDF
    res = client.post("/api/samples/sample-uk-pdf/load")
    assert res.status_code == 200
    doc = res.json()
    doc_id = doc["document_id"]
    assert doc["page_count"] == 2

    ex = doc["extraction"]
    assert "ELEANOR" in (ex["full_name"]["value"] or "").upper()
    assert "THORNTON" in (ex["full_name"]["value"] or "").upper()
    assert ex["licence_number"]["value"] == "THORN908142EM9AB"
    assert ex["date_of_expiry"]["value"] == "21/05/2031"
    assert ex["date_of_issue"]["value"] == "22/05/2021"
    assert ex["date_of_birth"]["value"] == "14/08/1992"
    assert "DVLA" in (ex["issuing_authority"]["value"] or "").upper()
    assert len(ex["vehicle_entitlements"]) == 4
    assert ex["vehicle_entitlements"][1]["restrictions"] == "79(3)"
    assert ex["vehicle_entitlements"][1]["source_page"] == 2
    details_map = {d["label"]: d["value"] for d in ex["additional_details"]}
    assert details_map.get("Document Discriminator") == "UK-DL-2021-88419"

    # 2. Fetch rendered page 2 image
    page2_res = client.get(f"/api/documents/{doc_id}/pages/2")
    assert page2_res.status_code == 200
    assert page2_res.headers["content-type"] == "image/png"

    # 3. Validation error when expiry <= issue date
    bad_form = {
        "full_name": "Eleanor May Thornton",
        "licence_number": "THORN908142EM9AB",
        "date_of_birth": "14/08/1992",
        "date_of_issue": "22/05/2021",
        "date_of_expiry": "21/05/2020",
        "address": "42 OAKWOOD CRESCENT, BRISTOL, BS8 4PL",
        "vehicle_classes": "AM / A / B1 / B",
        "issuing_authority": "DVLA SWANSEA",
        "additional_details": [],
        "notes": "",
    }
    bad_save = client.post(f"/api/documents/{doc_id}/record", json=bad_form)
    assert bad_save.status_code == 422

    # 4. Edit & save valid form
    valid_form = {
        **bad_form,
        "date_of_expiry": "21/05/2031",
        "address": "42 Oakwood Crescent, Bristol, BS8 4PL (Verified)",
        "notes": "Verified against front and back pages.",
    }
    save_res = client.post(f"/api/documents/{doc_id}/record", json=valid_form)
    assert save_res.status_code == 200
    saved = save_res.json()
    assert "address" in saved["edited_fields"]

    # 5. Grounded Q&A (available info + unavailable info anti-hallucination)
    q1 = client.post(f"/api/documents/{doc_id}/ask", json={"question": "What is the licence expiry date?"})
    assert q1.status_code == 200
    a1 = q1.json()
    assert a1["found_in_document"] is True
    assert "21/05/2031" in a1["answer"]
    assert len(a1["citations"]) >= 1

    q2 = client.post(f"/api/documents/{doc_id}/ask", json={"question": "What vehicles is this person authorised to drive?"})
    assert q2.status_code == 200
    a2 = q2.json()
    assert a2["found_in_document"] is True
    assert "B" in a2["answer"]

    q3 = client.post(f"/api/documents/{doc_id}/ask", json={"question": "What is the holder's passport number?"})
    assert q3.status_code == 200
    a3 = q3.json()
    assert a3["found_in_document"] is False
    assert a3["citations"] == []


def test_sample_india_png_ocr_extraction():
    res = client.post("/api/samples/sample-india-png/load")
    assert res.status_code == 200
    doc = res.json()
    assert doc["page_count"] == 1
    ex = doc["extraction"]
    assert "ARJUN" in (ex["full_name"]["value"] or "").upper()
    assert "KA03" in (ex["licence_number"]["value"] or "").upper()
    assert "17-07-2039" in (ex["date_of_expiry"]["value"] or "")
    assert "MCWG" in (ex["vehicle_classes"]["value"] or "").upper()


def test_direct_jpeg_upload_and_non_ascii_filename():
    from io import BytesIO
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (600, 320), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((24, 30), "Name: TEST DRIVER", fill=(0, 0, 0))
    draw.text((24, 70), "DL No: DL99 20200012345", fill=(0, 0, 0))
    buf = BytesIO()
    img.save(buf, format="JPEG")

    res = client.post(
        "/api/documents/upload",
        files={"file": ("라이센스.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["mime_type"] == "image/jpeg"
    assert body["filename"] == "document.jpg"
    assert body["page_count"] == 1
