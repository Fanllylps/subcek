# subcek

Cek subtitle SRT dan WebVTT sebelum video diunggah. Kamu bisa menemukan teks yang terlalu cepat hilang, baris yang terlalu panjang, dan dua subtitle yang muncul bersamaan. File asli tetap utuh dan tidak diunggah.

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

## Jalankan dari folder mana pun

Dari folder repo, aktifkan lingkungan virtual Python lalu jalankan `python -m pip install .`. Kalau memakai pipx, cukup jalankan `pipx install .`. Titik di akhir perintah berarti kode yang dipasang berasal dari folder ini.

Coba `subcek --help`. Setelah terpasang, kamu bisa mengganti `python subcek.py` di semua contoh dengan `subcek`.

## Cek subtitle sendiri

```sh
python subcek.py "video saya.srt" --max-cps 17 --max-width 36
```

Tanpa kedua opsi itu, batas awalnya 20 karakter per detik dan 42 karakter per baris. Sesuaikan dengan penontonmu. Kalau dua orang memang bicara bersamaan, periksa adegannya sebelum menggeser waktu.

Simpan file sebagai UTF-8. Tulis waktu seperti `00:00:01,800 --> 00:00:04,000`. Beri nomor di atas setiap rentang waktu dan sisipkan satu baris kosong antarblok.

Kalau nomor hilang, `INDEX` tetap muncul. Selama baris waktunya terbaca, subcek juga memeriksa teks dan waktunya dengan nomor sementara sesuai urutan.

## Setelah video dipotong

Misalnya, video kamu sekarang berdurasi 6,8 detik. Subtitle terakhir di file contoh berakhir pada detik ke-7. Coba periksa dengan perintah ini.

```sh
python subcek.py examples/ready.srt --duration 00:00:06,800
```

Hasil `CLIPPED` di baris 11 berarti 200 milidetik terakhir terpotong. Kalau subtitle baru mulai tepat saat video selesai atau sesudahnya, hasilnya `OUTSIDE`. Subtitle yang selesai tepat di akhir video tetap lolos.

Kamu juga bisa menulis `--duration 6.8` atau `--duration 6,8`. Masukkan durasi hasil ekspor, minimal 1 milidetik dan maksimal enam angka desimal. File video tidak diperlukan. Kecepatan baca tetap dihitung dari waktu asli di subtitle.

## Cek hasil ekspor WebVTT

Jalankan `python subcek.py examples/station.vtt`. Simpan file dalam UTF-8 dan awali dengan `WEBVTT`. Sisipkan baris kosong setelah judul dan di antara blok subtitle. Waktu memakai titik, misalnya `00:01.250 --> 00:03.000`. Bagian jam boleh dihilangkan.

Label dan posisi tiap blok boleh dikosongkan. Laporan memakai urutan subtitle dan nomor baris. Pemeriksa melewati blok `NOTE`, `STYLE`, dan `REGION` serta mengabaikan tag umum saat menghitung karakter. Gaya dan posisi teks di layar tidak diperiksa.

Kalau baris waktu WebVTT rusak dan pemisah antarblok hilang, pemeriksaan lanjut dari baris waktu lengkap berikutnya.

## Periksa beberapa file sekaligus

```sh
python subcek.py examples/ready.srt examples/bandung.srt --json
```

Batas yang kamu pilih berlaku untuk semua file. Daftar `files` di laporan JSON mengikuti urutan perintah. Nomor `input` dimulai dari 1, jadi kamu bisa mencocokkan hasilnya tanpa menampilkan nama file.

Kalau satu file gagal dibaca, kolom `error` berisi `read` atau `encoding`. Folder juga dihitung sebagai kesalahan. File lain tetap diperiksa dan kode keluar menjadi 2.

## Baca dari editor atau terminal

Pakai tanda minus untuk membaca dari input standar. Contoh di shell Linux atau macOS berikut mengirim isi file ke subcek.

    python subcek.py - --json < examples/ready.srt

Input standar boleh dipakai sekali bersama file lain. Keduanya mendukung UTF-8 dan UTF-16 dengan penanda urutan byte (BOM). Kalau editor lama memakai encoding lokal, simpan salinan SRT dalam UTF-8 dulu.

## Cek waktu subtitle terjemahan

```sh
python subcek.py terjemahan.srt --reference asli.srt --tolerance-ms 40
```

Urutan blok menentukan pasangan subtitle. Nomor dan teks boleh berbeda. Tanpa toleransi, waktu mulai dan selesai harus sama persis. Contoh ini mengizinkan selisih hingga 40 milidetik pada tiap batas. Jika muncul `SYNC` dengan `Start +80 ms, end -30 ms`, terjemahan mulai 80 milidetik lebih lambat dan selesai 30 milidetik lebih awal.

Kalau jumlah blok berbeda, `COUNT` menampilkan kedua jumlah itu. Perbandingan waktu dilewati, tetapi pemeriksaan lain tetap berjalan pada terjemahan. Jika format waktu acuan rusak, kode keluarnya 2.

Kalau semua waktu mulai dan selesai terlambat tepat 250 ms, laporan teks menampilkan satu OFFSET dan menyarankan agar seluruh subtitle dimajukan 250 ms. Ini berlaku untuk minimal dua blok dengan selisih di luar toleransi. Jika pergeserannya berbeda meski hanya 1 ms, laporan tetap menampilkan SYNC per blok. JSON selalu merinci hasil per blok. File asli tetap utuh.

## Atur batas durasi, jeda, dan baris

    python subcek.py examples/ready.srt --min-duration-ms 800 --min-gap-ms 80 --max-lines 2

Perintah ini menandai subtitle yang tampil kurang dari 800 ms (SHORT), jeda di bawah 80 ms (PAUSE), dan blok berisi lebih dari dua baris (LINES). Blok kedua pada contoh mendapat PAUSE karena langsung muncul saat blok pertama berakhir. Jika dua blok bertumpuk, pemeriksaan jeda hanya melaporkan OVERLAP. Ketiga batas ini opsional dan bisa dipakai terpisah.

Baris yang hanya berisi tag format dilewati saat menghitung jumlah baris dan kecepatan baca. Peringatan lebar teks tetap memakai nomor baris pada file asli.

## Cari subtitle yang paling cepat dibaca

    $ python subcek.py examples/ready.srt --stats
    3 cues checked, 0 findings
    Coverage 6900 ms, peak 16.4 chars/s at line 6, longest line 36 chars

Bagian yang butuh kecepatan baca tertinggi dimulai di baris waktu ke-6. Total durasi tampilnya subtitle 6,9 detik. Waktu saat dua subtitle bertumpuk dihitung sekali. Statistik memakai seluruh rentang waktu subtitle meski kamu menyertakan `--duration`. Blok dengan durasi nol atau negatif dilewati.

Dengan `--json --stats`, tiap file yang terbaca punya objek `stats` berisi `coverage_ms`, `peak_cps`, `peak_line` dan `longest_line_chars`. Dua nilai `peak` berisi null jika tidak ada durasi positif.

## Laporan

Tambahkan `--json` untuk laporan tanpa isi subtitle atau nama file. Pesan kesalahan saat membuka file bisa menyertakan lokasinya. Kode keluar 0 berarti tidak ada temuan, 1 berarti ada yang perlu diperiksa, dan 2 berarti ada masalah pada perintah atau file.

[Daftar kode dan batas pemeriksaan](README.md#check-your-own-captions) · [Panduan kontribusi](CONTRIBUTING.md) · [Lisensi MIT](LICENSE)
