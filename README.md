# Praktikum Agentic AI — LibFlow AI

Pengerjaan Praktikum 1, 2, dan 3 Modul Praktikum Agentic AI (Machine Learning, D4 Teknik Informatika, Universitas Harkat Negeri).
- **Nama**: Tesa Dian Saputri
- **Kelas:** 5A
- **Laporan:** [laporan/LAPORAN.md](laporan/LAPORAN.md)
- **Kode:** [libflow-ai/](libflow-ai/), dikembangkan dari [kucingcoder/Agentic-AI](https://github.com/kucingcoder/Agentic-AI)

## Menjalankan

```bash
cd libflow-ai
cp .env.example .env      # isi SUMOPOD_API_KEY
uv venv
uv pip install -e ".[dev]"
uv run pytest             # tidak perlu API key
uv run python -m app.main # http://127.0.0.1:8000
```

## Yang ditambahkan

| Latihan | Perubahan |
| :--- | :--- |
| 2.1 | Tool `list_my_loans` di agen dan server MCP |
| 2.2 | Eksperimen prompt: kalimat motivasi di akhir jawaban |
| 2.3 | Tool `get_room_detail` |
| Diskusi 2 no. 3 | `list_my_loans` hanya untuk NIM pengguna aktif |
| 3.2 | Batas durasi booking dibaca dari satu konfigurasi |
| 3.3 | Guardrail booking lebih dari 7 hari dan validasi tanggal |
| 3.1, 3.4 | Uji otomatis HITL, retry, dan idempotensi |
