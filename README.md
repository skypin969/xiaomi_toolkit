# Xiaomi Toolkit

Menjalankan perintah root di HP Xiaomi lewat Termux. Saat ini isinya DEBLOAT & RESTORE APP untuk paket user 0.

## Syarat

- HP sudah di-root (Magisk atau KernelSU).
- Termux sudah diberi izin root.

## Menjalankan

Repo ini public, jadi tidak perlu login atau token.

### Pertama kali, atau untuk memperbarui

Perintah ini mengunduh pemasangan awal, lalu menjalankannya. Pemasangan memasang Git dan Python, mengunduh atau memperbarui toolkit, memasang font JetBrainsMono, dan mengatur bar tombol Termux. Setelah selesai, tutup Termux lalu buka lagi supaya bar tombol baru tampil. Aman dijalankan berulang kali.

```
cd ~ && curl -fsSL -o setup-xiaomi.sh https://raw.githubusercontent.com/skypin969/xiaomi_toolkit/main/setup.sh && sh setup-xiaomi.sh; cd ~
```

- Langkah pertama mengecek root lewat `su`. Kalau Magisk atau KernelSU meminta izin, pilih izinkan.
- Kalau unduhan font gagal, langkah font dilewati dan pemasangan tetap selesai.
- Kalau pemasangan berhenti dengan tulisan "Pemasangan gagal", isi log ada di `~/xiaomi-setup.log`.

### Menjalankan saja (sudah pernah dipasang)

Pakai perintah ini kalau tidak ingin memperbarui, atau kalau tidak ada internet.

```
python ~/xiaomi_toolkit/xiaomi_toolkit.py
```

Perintah ini tidak pindah folder, jadi prompt setelah keluar tetap di `~`.

## Cara memakai

- Tombol panah atas dan bawah untuk pindah pilihan. Di Termux, tombol panah ada di baris tombol tambahan.
- Enter untuk memilih.
- Ctrl+C untuk keluar, atau untuk membatalkan proses yang sedang berjalan.
- Lebar layar minimal 40 kolom. Kalau Termux terlalu sempit, layar menampilkan pesan dan kembali normal setelah lebarnya cukup.

## Peringatan

- DELETE menjalankan `pm uninstall --user 0` tanpa `-k`, jadi data aplikasi ikut terhapus. Jangan dipakai untuk aplikasi yang penting.
- INSTALL memasang ulang paket yang sudah dihapus untuk user 0.
- Jangan menutup Termux sebelum proses selesai.

## Status

- Belum diuji di HP sungguhan. Hasil OK dan FAILED didasarkan pada output perintah `pm` dan `cmd package`, jadi periksa lagi hasilnya di HP.
- Menu REDMI APP berisi HOS GLOBAL dengan daftar paket sendiri, terpisah dari POCO APP.
