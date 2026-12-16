# Xiaomi Toolkit

Menjalankan perintah root di HP Xiaomi lewat Termux. Saat ini isinya DEBLOAT & RESTORE APP untuk paket user 0.

## Syarat

- HP sudah di-root (Magisk atau KernelSU).
- Termux sudah diberi izin root.

## Instalasi

Repo ini public, jadi tidak perlu login atau token. Perintah ini aman dijalankan ulang: kalau folder sudah ada, clone dilewati dan kode diperbarui.

```
cd ~ && pkg install -y git python && ([ -d xiaomi_toolkit ] || git clone https://github.com/skypin969/xiaomi_toolkit) && cd xiaomi_toolkit && git pull
```

## Menjalankan

```
cd ~/xiaomi_toolkit && python xiaomi_toolkit.py
```

## Memperbarui

```
cd ~/xiaomi_toolkit && git pull
```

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
- Menu REDMI APP belum berisi pilihan apa pun, hanya EXIT.
