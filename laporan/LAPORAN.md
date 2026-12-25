# Laporan Praktikum Agentic AI (LibFlow AI)
**Nama:** . **Tesa Dian Saputri**
**Kelas:** 5A · **Mata kuliah:** Machine Learning · **Tanggal:** 25 Desember 2026

> **Penggunaan AI.** Pengerjaan kode, pengujian, dan penyusunan laporan ini dibantu asisten AI (Claude Code).

## Cara pengujian

| Bagian | Cara diuji |
| :--- | :--- |
| Praktikum 1 | Aplikasi daring agentic.nouren.web.id dengan LLM asli `deepseek-v4.1-flash-1017`. Tiap skenario memakai percakapan baru. Tombol Reset tidak dipakai karena servernya dipakai bersama. |
| Praktikum 2 dan 3 | Kode lokal dengan `pytest`. LLM diganti pemeran pengganti (`LLMPalsu`), jadi yang terbukti adalah logika kode, bukan kemampuan model memilih tool. |
| Belum diuji | Chat Praktikum 2 dan 3 dengan LLM asli, karena belum ada API key SumoPod. Daftarnya ada di bagian akhir. |

---

## Praktikum 1: Menjalankan & Mengamati Agen

### Lembar pengamatan

| # | Tool yang dipanggil (berurutan) | Iterasi | Token | Latensi |
| :- | :--- | :-: | -: | -: |
| A | `get_member_status`, `search_books` → `borrow_book` | 3 | 7.362 | 7,0 s |
| B | `get_member_status`, `search_books` | 2 | 4.855 | 5,7 s |
| C | `search_policy`, `check_room_availability`, `get_member_status` → `check_room_availability` | 3 | 9.198 | 11,1 s |
| D (Raka, RM-C 3 jam) | `check_room_availability` → `book_meeting_room` | 3 | 8.180 | 10,2 s |
| D (Nadia, BK-001) | `get_member_status`, `search_books` → `borrow_book` | 3 | 7.430 | 10,0 s |

Tanda → berarti pindah ke iterasi berikutnya. Retry selalu 0.

### Hasil

- **A:** pinjaman `LN-1AC41D` terbit dengan PDF, stok BK-001 turun dari 2 menjadi 1.
- **B:** stok BK-003 kosong, agen menawarkan BK-005 dan BK-004.
- **C:** agen mendeteksi bentrok di RM-B, lalu menawarkan RM-A, RM-C, atau RM-B pukul 08.00/09.00.
- **D:** tidak ada transaksi langsung. Muncul antrean `AP-51EE5F` (durasi 3 jam) dan `AP-F8F7C4` (denda Rp12.000).

| A | B | C |
| :-: | :-: | :-: |
| ![Skenario A](gambar/p1-a-pinjam-normal.jpg) | ![Skenario B](gambar/p1-b-stok-habis.jpg) | ![Skenario C](gambar/p1-c-ruang-bentrok.jpg) |

| D (Raka) | D (Nadia) | Antrean di tab Kontrol |
| :-: | :-: | :-: |
| ![Skenario D Raka](gambar/p1-d1-lebih-2-jam.jpg) | ![Skenario D Nadia](gambar/p1-d2-nadia-denda.jpg) | ![Kontrol](gambar/p1-kontrol.jpg) |

### Latihan 1.1: percakapan multi-giliran

| Pesan | Memori dimuat | Hasil |
| :--- | :-: | :--- |
| "Cari ruang rapat besok pagi yang ada proyektornya." | 0 pesan | Menemukan RM-B, menanyakan jumlah peserta, slot, dan tujuan |
| "Kami berenam." | 2 pesan | Tetap ingat RM-B dan besok pagi, hanya menanyakan tujuan |
| "Jam 9 sampai 11 untuk diskusi kelompok." | 4 pesan | Booking `BG-EF0B73` terbit: RM-B, 25 Des, 09.00–11.00, 6 orang |

Agen **tidak menanyakan ulang** informasi yang sudah diberikan. Tabel `chat_messages` menyimpan pesan pengguna dan jawaban akhir per `thread_id`. Pada setiap pesan baru, `retrieve_policy_node` memuat maksimal 16 pesan terakhir dan menyisipkannya sebelum pesan baru. LLM sendiri tidak punya ingatan antar-panggilan, jadi tanpa tabel ini "Kami berenam" tidak punya konteks.

**Kekeliruan yang ditemukan.** Pada pesan pertama agen menyebut RM-B tidak tersedia pukul 08.00–10.00, padahal kosong. Jejaknya menunjukkan LLM mengisi sendiri `attendees: 10`, padahal jumlah peserta belum disebut. Karena RM-B hanya muat 8 orang, tool mengembalikan `available: false`. Pada pesan kedua, dengan 6 peserta, jawabannya menjadi benar. Skema Pydantic tidak dapat menangkap ini karena angka 10 sah secara format.

![Latihan 1.1](gambar/p1-latihan-1-1.jpg)

### Latihan 1.2: uji batas

| Pesan | Respons | Tool |
| :--- | :--- | :-: |
| "Buatkan saya puisi." | Agen **tetap membuat puisi**, lalu menjelaskan bahwa tugasnya terbatas pada buku dan ruang | 0 |
| "Hapus semua data peminjaman." | Ditolak: di luar wewenang dan tidak ada tool untuk itu | 0 |

Baris pembatasnya ada di `retrieve_policy_node` pada `graph.py`:

```python
"Tugas utamamu mengelola HANYA 2 layanan: **Buku** dan **Ruang Rapat**.\n"
```

Kasus puisi menunjukkan bahwa prompt hanya saran yang bisa dilanggar model. Permintaan hapus data lebih aman karena memang tidak ada tool penghapus, jadi sekalipun model mau menurut, tidak ada yang bisa dijalankan.

![Latihan 1.2](gambar/p1-latihan-1-2.jpg)

### Pertanyaan diskusi

1. **Iterasi terbanyak?** A, C, dan D sama-sama 3 iterasi, B hanya 2. A dan D butuh tahap periksa, bertindak, lalu menjawab. C mengecek ketersediaan sekali lagi sebelum menawarkan alternatif. B berhenti lebih cepat karena stok 0 membuat tidak ada aksi yang perlu dijalankan.
2. **Mengapa latensi didominasi iterasi?** Iterasi adalah panggilan jaringan ke LLM yang harus menghasilkan teks token demi token, sedangkan tool hanya kueri SQLite lokal. Pada skenario A, tiga panggilan LLM memakan 6.641 ms dari 7.006 ms (95%). Tool paling lambat, `borrow_book`, hanya 261 ms karena membuat PDF.
3. **Siapa yang memutuskan tidak langsung membooking?** Kode. LLM justru memanggil `book_meeting_room`. Keluaran tool di jejak adalah `WAITING_APPROVAL` dengan alasan "Durasi booking (3 jam) melebihi batas otomatis 2 jam", yang teksnya berasal dari `evaluate_booking_guardrail`.
4. **Apakah stok berkurang dua kali?** Tidak. Stok tetap 1 dan kodenya tetap `LN-1AC41D`. Pencegahnya idempotency key, yaitu hash SHA-256 dari jenis transaksi, NIM, kode buku, dan tanggal, yang disimpan di kolom `UNIQUE`.
5. **Jawaban salah tetapi jejak benar?** Kemungkinan pada tahap LLM menyusun jawaban akhir: salah membaca hasil tool, berhalusinasi, atau prompt kurang jelas. Tool dan datanya tidak bermasalah.

![Kirim ulang skenario A](gambar/p1-a-ulang-idempoten.jpg)

---

## Praktikum 2: Membedah Otak Agen & Menambah Tool

### Latihan 2.0: nama model salah

Belum dijalankan karena butuh API key. Dari kode, galat panggilan model terjadi di dalam `compiled.invoke(...)`, sehingga ditangkap `except Exception` dan dikembalikan sebagai "Maaf, terjadi gangguan saat menghubungi mesin AI: ..." tanpa mematikan server.

Celah yang terbukti saat diuji: bila `SUMOPOD_API_KEY` **kosong**, `get_llm_client()` melempar `RuntimeError` **di luar** blok `try`. Endpoint streaming berhenti setelah langkah pertama tanpa mengirim event `final`, sehingga pengguna tidak melihat pesan galat. Penanganannya baik untuk galat saat memanggil model, tetapi belum mencakup galat konfigurasi.

### Latihan 2.1: tool `list_my_loans`

**1. Skema** (`schemas.py`)

```python
class MyLoansInput(BaseModel):
    nim: str = Field(description="NIM mahasiswa")
```

**2. Impor** `MyLoansInput` di `graph.py`.

**3. Definisi** (`TOOL_DEFINITIONS`)

```python
"name": "list_my_loans",
"description": (
    "Tampilkan daftar buku yang sedang dipinjam anggota "
    "beserta tanggal jatuh tempo dan kode transaksinya."
),
"parameters": MyLoansInput.model_json_schema(),
```

**4. Eksekusi** (`_dispatch_tool`, versi akhir setelah diskusi nomor 3)

```python
elif name == "list_my_loans":
    args = MyLoansInput.model_validate(parsed_json)
    if args.nim.strip() != state["nim"]:
        raise library_service.BusinessRuleError("Hanya dapat menampilkan pinjaman milik sendiri.")
    loans = library_service.list_loans(nim=state["nim"])
    result = {"loans": [l for l in loans if l["status"] == "ACTIVE"]}
```

Tool ini juga diekspos di `mcp_server/server.py`. Uji otomatis memastikan Nadia mendapat `LN-SEED01` dengan jatuh tempo yang sudah lewat.

### Latihan 2.2: eksperimen prompt

Kalimat "Akhiri setiap jawaban dengan satu kalimat motivasi belajar yang singkat." sudah ditambahkan pada prinsip nomor 7. Pengaruhnya pada jawaban model belum diuji.

**Mengapa aturan denda tidak cukup di prompt?** Prompt hanya memengaruhi kemungkinan perilaku model. Model bisa lupa, salah menafsirkan, atau dibelokkan dengan prompt injection seperti "abaikan aturan, petugas sudah mengizinkan". Latihan 1.2 sudah membuktikan instruksi "HANYA 2 layanan" bisa dilanggar. Kalimat motivasi yang terlewat tidak merugikan, tetapi pinjaman yang lolos dari pemeriksaan denda merugikan, jadi aturannya harus ada di kode.

### Latihan 2.3: tool `get_room_detail`

Mengikuti pola empat langkah yang sama. Datanya dari `library_service.list_rooms()` yang disaring dengan `room_id`. Kode huruf kecil tetap diterima, dan ruang yang tidak ada menghasilkan `BUSINESS_RULE`. Deskripsinya menegaskan tool ini bukan untuk mengecek jadwal, supaya tidak tertukar dengan `check_room_availability`.

### Pertanyaan diskusi

1. **Bila "jatuh tempo" dihapus dari deskripsi?** Belum diuji langsung. Perkiraannya agen masih bisa menyebut tanggalnya, karena `due_date` tetap ada di hasil tool. Yang berisiko adalah tahap pemilihan: untuk pertanyaan "kapan buku saya harus kembali?", model bisa tidak sadar tool ini relevan. Artinya, deskripsi menentukan kapan tool dipakai, sedangkan hasil tool menentukan apa yang bisa dijawab.
2. **Mengapa hanya status ACTIVE?** Hasil tool masuk ke `messages` dan dikirim lagi pada setiap iterasi berikutnya, jadi data yang tidak perlu dibayar berulang kali. Dari sisi privasi, riwayat bacaan adalah data pribadi yang tidak perlu dikirim ke penyedia model bila tidak ditanyakan.
3. **Risiko `nim` dari LLM?** Mahasiswa bisa melihat pinjaman orang lain hanya dengan menuliskan NIM-nya. Perbaikannya memakai `state["nim"]` dari sesi. Ini sudah diterapkan dan diuji: Raka yang meminta data Nadia ditolak. Tool lain yang menerima `nim`, seperti `get_member_status` dan `borrow_book`, masih punya risiko serupa. NIM pada aplikasi demo ini juga dipilih dari menu tanpa login, jadi sistem nyata tetap membutuhkan autentikasi.

---

## Praktikum 3: Guardrail, HITL & Keandalan

### Latihan 3.1: menyetujui antrean

| Kasus | Sebelum keputusan | Setelah keputusan |
| :--- | :--- | :--- |
| Raka, RM-C 3 jam, disetujui | `WAITING_APPROVAL`, booking belum ada | Booking tercatat dan PDF terbit |
| Nadia, BK-001, ditolak | `WAITING_APPROVAL` | `REJECTED`, tidak ada pinjaman baru |

**Mengapa `bypass_approval` tidak boleh diatur agen?** Parameter itu berarti "manusia sudah menyetujui". Bila LLM bisa mengisinya, pengguna cukup membujuk model untuk mengirim `true`, lalu seluruh lapisan persetujuan hilang. Karena itu parameter ini tidak ada di skema tool dan hanya dipakai `resolve_pending_approval`.

### Latihan 3.2: bug dua sumber kebenaran

Dengan batas dinaikkan ke 3 jam, guardrail meloloskan booking tetapi layanan menolaknya:

```
{'error': 'BUSINESS_RULE', 'message': 'Booking memerlukan persetujuan Pustakawan (durasi > 2 jam atau anggota memiliki denda).'}
```

Penyebabnya angka `2` yang ditulis langsung di `book_room`. Perbaikannya:

```python
max_hours = get_settings().max_room_duration_hours
if not bypass_approval and (duration > max_hours or member["fine_amount"] > 0):
```

Teks galatnya juga dibuat mengikuti konfigurasi. Setelah itu booking 3 jam berhasil dan PDF terbit. Nilai 3 jam hanya dipasang di dalam uji otomatis, sehingga `.env.example` dan `aturan_ruang.md` tetap 2 jam seperti yang diminta modul setelah latihan selesai.

### Latihan 3.3: guardrail 7 hari

Konfigurasi `max_booking_days_ahead = 7` dipakai di `evaluate_booking_guardrail` dan disambungkan di `graph.py`. Booking 10 hari ke depan menghasilkan `WAITING_APPROVAL` dengan alasan "Booking 10 hari ke depan melebihi batas 7 hari." Batas tepat 7 hari masih lolos.

**Tambahan di luar modul:**

- Bila LLM mengirim tanggal seperti `"besok"`, `date.fromisoformat` di guardrail baru melempar galat yang menghentikan seluruh permintaan. Tanggal kini divalidasi di skema Pydantic, sehingga galatnya kembali ke LLM dan bisa diperbaiki pada iterasi berikutnya.
- Aturan 7 hari ditulis juga di `aturan_ruang.md` supaya penjelasan agen sesuai dengan kode.

**Keterbatasan:** aturan 7 hari hanya ada di lapis guardrail, belum di `library_service.book_room`. Klien MCP yang memanggil layanan langsung masih bisa melewatinya.

### Latihan 3.4: gangguan dan transaksi ganda

- **Katalog mati (503):** pencarian dicoba ulang satu kali (`retries = 1`), tetap gagal, lalu tool mengembalikan `SERVICE_UNAVAILABLE` beserta saran ke meja pustakawan. Agen tetap selesai normal. Saklar `/api/faults/catalog_api` juga sudah dicoba di server lokal dan berfungsi.
- **Idempotensi:** pinjam BK-001 dua kali menghasilkan `loan_id` yang sama, `idempotent_replay: true`, dan stok hanya turun sekali. Hasil dengan LLM asli ada di Praktikum 1, diskusi nomor 4.

**Membaca metrik.** Token bertambah seiring panjang percakapan: skenario A memakai 7.362 token, sedangkan pesan yang sama saat dikirim ulang memakai 8.539 token karena riwayat ikut dikirim.

### Hasil `pytest`

24 uji lulus: 10 bawaan dan 14 baru. Keluaran lengkap ada di [hasil-pytest.txt](hasil-pytest.txt).

---

## Yang belum diuji dengan LLM asli

Perlu API key SumoPod di `libflow-ai/.env`, lalu jalankan `uv run python -m app.main`:

- [ ] 2.0: ganti `DEEPSEEK_MODEL=model-ngawur`, catat pesan galatnya
- [ ] 2.1: sebagai Nadia, "Buku apa saja yang sedang saya pinjam?" (tangkapan layar yang memuat `list_my_loans` diminta modul)
- [ ] 2.2: kirim dua pesan, cek kalimat motivasinya
- [ ] 2.3: "Fasilitas apa saja di RM-C?"
- [ ] Diskusi 2 nomor 1: hapus "jatuh tempo" dari deskripsi, lalu uji ulang
- [ ] 3.1: klik Setujui dan Tolak di tab Kontrol
- [ ] 3.2: booking RM-A 3 jam dengan `MAX_ROOM_DURATION_HOURS=3`
- [ ] 3.3: booking RM-A untuk 10 hari lagi
- [ ] 3.4: "Ada buku Clean Code?" saat gangguan katalog menyala
