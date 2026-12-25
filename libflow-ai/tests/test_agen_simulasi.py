"""Uji alur penuh LangGraph tanpa API key.

LLM diganti pemeran pengganti (LLMPalsu) yang membalas sesuai naskah. Yang diuji adalah
bagian kode: dispatch tool, validasi, guardrail, retry, dan idempotensi. Kemampuan model
memilih tool TIDAK diuji di sini.
"""
from datetime import date, timedelta
import json
from types import SimpleNamespace as NS

import pytest

from app import config
from app.agent import graph
from app.db.seed import seed_db
from app.services import library_service

RAKA, NADIA = "2301001", "2301002"


def hari(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


class LLMPalsu:
    """Tiap elemen naskah: (nama_tool, argumen) atau teks jawaban akhir."""

    def __init__(self, *naskah):
        self.naskah = list(naskah)
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **_):
        langkah = self.naskah.pop(0)
        if isinstance(langkah, str):
            msg = NS(content=langkah, tool_calls=None)
        else:
            nama, argumen = langkah
            fungsi = NS(name=nama, arguments=json.dumps(argumen))
            msg = NS(content="", tool_calls=[NS(id="call_1", function=fungsi)])
        return NS(choices=[NS(message=msg)], usage=None)


@pytest.fixture()
def agen(tmp_path, monkeypatch):
    settings = config.get_settings()
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "uji.db"))
    monkeypatch.setattr(settings, "pdf_output_dir", str(tmp_path))
    monkeypatch.setattr(settings, "max_room_duration_hours", 2.0)
    seed_db()

    def jalankan(nim, tool, argumen):
        monkeypatch.setattr(graph, "get_llm_client", lambda: LLMPalsu((tool, argumen), "Selesai."))
        hasil = graph.run_library_agent("THR-UJI", nim, "pesan uji")
        langkah = [s for s in hasil["trace"]["steps"] if s["title"] == f"MCP Tool: {tool}"]
        assert langkah, hasil["answer"]
        return langkah[0]["detail"]["output"], hasil

    return jalankan


def booking(tanggal, mulai=9, selesai=11, ruang="RM-A", orang=4):
    return {
        "nim": RAKA, "room_id": ruang, "booking_date": tanggal,
        "start_hour": mulai, "end_hour": selesai, "attendees": orang, "purpose": "rapat proyek",
    }


# --- Praktikum 2 -----------------------------------------------------------

def test_list_my_loans_menampilkan_pinjaman_nadia(agen):
    out, _ = agen(NADIA, "list_my_loans", {"nim": NADIA})
    assert [l["loan_id"] for l in out["loans"]] == ["LN-SEED01"]
    assert out["loans"][0]["due_date"] < date.today().isoformat()


def test_list_my_loans_menolak_nim_orang_lain(agen):
    out, _ = agen(RAKA, "list_my_loans", {"nim": NADIA})
    assert out["error"] == "BUSINESS_RULE"
    assert "loans" not in out


def test_get_room_detail(agen):
    out, _ = agen(RAKA, "get_room_detail", {"room_id": "rm-c"})
    assert (out["capacity"], out["floor"]) == (12, "Lantai 3")
    assert "Smartboard" in out["facilities"]


def test_get_room_detail_ruang_tidak_ada(agen):
    out, _ = agen(RAKA, "get_room_detail", {"room_id": "RM-Z"})
    assert out["error"] == "BUSINESS_RULE"


# --- Praktikum 3 -----------------------------------------------------------

def test_latihan_3_2_batas_durasi_ikut_konfigurasi(agen, monkeypatch):
    monkeypatch.setattr(config.get_settings(), "max_room_duration_hours", 3.0)
    out, hasil = agen(RAKA, "book_meeting_room", booking(hari(1), 9, 12))
    assert out.get("status") == "CONFIRMED", out
    assert hasil["pdf_urls"]


def test_latihan_3_1_hitl_disetujui(agen):
    out, _ = agen(RAKA, "book_meeting_room", booking(hari(1), 9, 12, "RM-C", 10))
    assert out["status"] == "WAITING_APPROVAL"
    assert not [b for b in library_service.list_bookings() if b["room_id"] == "RM-C"]

    res = library_service.resolve_pending_approval(out["approval_id"], approved=True)
    assert res["execution_result"]["pdf_url"].endswith(".pdf")
    assert [b for b in library_service.list_bookings() if b["room_id"] == "RM-C"]


def test_latihan_3_1_hitl_ditolak(agen):
    out, _ = agen(NADIA, "borrow_book", {"nim": NADIA, "book_id": "BK-001"})
    res = library_service.resolve_pending_approval(out["approval_id"], approved=False)
    assert res["status"] == "REJECTED"
    assert [l["loan_id"] for l in library_service.list_loans(NADIA)] == ["LN-SEED01"]


def test_latihan_3_4_gangguan_dicoba_ulang_lalu_jujur(agen):
    library_service.set_fault("catalog_api", True)
    out, hasil = agen(RAKA, "search_books", {"query": "Clean Code"})
    assert out["error"] == "SERVICE_UNAVAILABLE"
    assert hasil["trace"]["retries"] == 1
    assert hasil["status"] == "completed"


def test_latihan_3_4_pinjam_ulang_idempoten(agen):
    argumen = {"nim": RAKA, "book_id": "BK-001"}
    pertama, _ = agen(RAKA, "borrow_book", argumen)
    kedua, _ = agen(RAKA, "borrow_book", argumen)
    assert kedua["idempotent_replay"] is True
    assert kedua["loan_id"] == pertama["loan_id"]
    assert library_service.search_books("BK-001")[0]["available_copies"] == 1


def test_latihan_3_3_booking_10_hari_lagi_masuk_antrean(agen):
    out, _ = agen(RAKA, "book_meeting_room", booking(hari(10)))
    assert out["status"] == "WAITING_APPROVAL"
    assert "10 hari ke depan" in out["reason"]


def test_tanggal_tidak_sah_tidak_membuat_agen_gagal(agen):
    out, hasil = agen(RAKA, "book_meeting_room", booking("besok"))
    assert out["error"] == "Validasi skema Pydantic gagal"
    assert hasil["status"] == "completed"
