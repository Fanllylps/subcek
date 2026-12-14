# subcek

Cek subtitle SRT sebelum video diunggah. Kamu bisa menemukan teks yang terlalu cepat hilang, baris yang terlalu panjang, dan dua subtitle yang muncul bersamaan. File asli tetap utuh dan tidak diunggah.

## Coba pakai contoh Bandung

Siapkan Python 3.11 atau lebih baru. Kamu cukup mengunduh [subcek.py](https://github.com/Fanllylps/subcek/raw/refs/heads/main/subcek.py) dan menaruhnya di folder subtitle. Kalau ingin mencoba dua file contoh, ambil seluruh repo dengan Git.

```sh
git clone https://github.com/Fanllylps/subcek.git
cd subcek
python subcek.py examples/bandung.srt
```

Di Windows, gunakan `py` kalau perintah `python` tidak dikenali.

- Baris 6 menunjukkan `OVERLAP`. Subtitle kedua masuk pada detik 1,8, padahal subtitle pertama baru selesai pada detik 2.
- Baris 11 menunjukkan `SPEED`. Penonton hanya punya satu detik untuk membaca 36 karakter.

Di [contoh perbaikan](examples/ready.srt), waktu tayang kalimat terakhir diperpanjang jadi 2,4 detik. Jalankan `python subcek.py examples/ready.srt` untuk membandingkan hasilnya.

## Cek subtitle sendiri

```sh
python subcek.py "video saya.srt" --max-cps 17 --max-width 36
```

Tanpa kedua opsi itu, batas awalnya 20 karakter per detik dan 42 karakter per baris. Sesuaikan dengan penontonmu. Kalau dua orang memang bicara bersamaan, periksa adegannya sebelum menggeser waktu.

Simpan file sebagai UTF-8. Tulis waktu seperti `00:00:01,800 --> 00:00:04,000`. Beri nomor di atas setiap rentang waktu dan sisipkan satu baris kosong antarblok.

Tambahkan `--json` untuk laporan tanpa isi subtitle atau nama file. Pesan kesalahan saat membuka file bisa menyertakan lokasinya. Kode keluar 0 berarti tidak ada temuan, 1 berarti ada yang perlu diperiksa, dan 2 berarti ada masalah pada perintah atau file.

[Daftar kode dan batas pemeriksaan](README.md#check-your-own-captions) · [Panduan kontribusi](CONTRIBUTING.md) · [Lisensi MIT](LICENSE)
