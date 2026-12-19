#!/usr/bin/env python3
"""Xiaomi Toolkit: menu di Termux untuk menjalankan perintah dengan akses root (DEBLOAT & RESTORE APP).

Tampilan 40 kolom. Layar digambar ulang di tempatnya, jadi tidak berkedip. Kalau ukuran layar berubah,
layar digambar ulang tanpa pecah. Kalau layar lebih pendek (keyboard muncul), bagian atas tetap tampil."""

import atexit
import contextlib
import os
import select
import signal
import subprocess
import sys
import termios
import textwrap
import threading
import tty

from daftar_paket import LIST_HOS_GLOBAL, LIST_HOS_TAIWAN, LIST_HOS_INDIA, LIST_HOS_4_GL, LIST_SHINKAI, LIST_REDMI_HOS_GLOBAL

LEBAR = 40
DALAM = LEBAR - 2  # lebar di dalam bingkai kiri dan kanan
TEKS = DALAM - 2  # lebar teks, dengan satu spasi di kiri dan kanan
ORANYE = "1;38;5;208"
TEBAL = "1"
ABU_ABU = "38;5;245"

MENU_UTAMA = ["DEBLOAT & RESTORE APP", "HOME ICON LABELS", "ANIMATION SCALE", "HOS FEATURES", "USB DEBUG", "EXIT"]
MENU_DEBLOAT = ["POCO APP", "REDMI APP", "EXIT"]
MENU_POCO = ["HOS GLOBAL", "HOS TAIWAN", "HOS INDIA", "HOS 4 GL", "SHINKAI", "EXIT"]
MENU_REDMI = ["HOS GLOBAL", "EXIT"]
MENU_HOS = ["DELETE", "INSTALL", "EXIT"]
# Setiap menu HOS punya daftar paketnya sendiri. Daftar antar region tidak dicampur.
DAFTAR_HOS = {
    "HOS GLOBAL": LIST_HOS_GLOBAL,
    "HOS TAIWAN": LIST_HOS_TAIWAN,
    "HOS INDIA": LIST_HOS_INDIA,
    "HOS 4 GL": LIST_HOS_4_GL,
    "SHINKAI": LIST_SHINKAI,
}
# DELETE hapus paket untuk user 0 dengan data ikut dihapus (tanpa -k).
# INSTALL pasang ulang paket untuk user 0.
PERINTAH_DELETE = "pm uninstall --user 0 {}"
PERINTAH_INSTALL = "cmd package install-existing {}"
# HOME ICON LABELS: satu perintah pengaturan, bukan daftar paket. 1 = matikan label, 0 = nyalakan label.
MENU_HOME_ICON = ["TURN OFF", "TURN ON", "EXIT"]
PERINTAH_HOME_ICON_DISABLE = "settings put system miui_home_no_word_model 1"
PERINTAH_HOME_ICON_ENABLE = "settings put system miui_home_no_word_model 0"
# ANIMATION SCALE: tiga skala animasi diubah sekaligus dalam satu panggilan root.
MENU_ANIMATION = ["FAST", "BALANCED", "NORMAL", "EXIT"]


def perintah_animasi(skala):
    return " && ".join(f"settings put global {nama} {skala}" for nama in
                       ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"))


PERINTAH_ANIMATION = {"FAST": perintah_animasi("0.0"), "BALANCED": perintah_animasi("0.5"),
                      "NORMAL": perintah_animasi("1.0")}
PESAN_SEMPIT = "SCREEN TOO NARROW. WIDEN TERMUX TO 40 COLUMNS OR MORE. THE MENU COMES BACK BY ITSELF."

KUNCI = threading.RLock()
LAYAR_TERAKHIR = [None]  # bingkai terakhir yang diminta, dipakai untuk digambar ulang saat ukuran berubah
TERTULIS = [None]  # baris yang sekarang tampil, supaya hanya baris yang berubah yang ditulis ulang
UKURAN_TERAKHIR = [None]
UKURAN_BERUBAH = threading.Event()
GEMA_ASLI = [None]


# ---------- terminal ----------

def ukuran_terminal():
    """Lebar dan tinggi layar terminal sekarang (kolom, baris)."""
    try:
        ukuran = os.get_terminal_size(sys.stdout.fileno())
        return (ukuran.columns, ukuran.lines)
    except OSError:
        return (LEBAR, 40)


def gema_mati():
    """Gema ketikan dimatikan selama program berjalan, supaya tombol panah tidak tertulis di bawah bingkai."""
    if sys.stdin.isatty() and GEMA_ASLI[0] is None:
        fd = sys.stdin.fileno()
        GEMA_ASLI[0] = termios.tcgetattr(fd)
        baru = termios.tcgetattr(fd)
        baru[3] &= ~termios.ECHO
        termios.tcsetattr(fd, termios.TCSANOW, baru)


def gema_pulihkan():
    if GEMA_ASLI[0] is not None:
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, GEMA_ASLI[0])
        GEMA_ASLI[0] = None


def sembunyikan_kursor():
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l")
        sys.stdout.flush()


def tampilkan_kursor():
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()


# Latar layar abu-abu gelap supaya beda dengan bar tombol Termux yang tetap hitam.
LATAR_LAYAR = "#3a3a3a"


def _pulihkan_latar():
    """Warna latar Termux dikembalikan saat program keluar, supaya sesi lain tidak ikut berubah."""
    if sys.stdout.isatty():
        sys.stdout.write("\033]111\007")
        sys.stdout.flush()


def pasang_latar_layar():
    if sys.stdout.isatty():
        sys.stdout.write("\033]11;%s\007" % LATAR_LAYAR)
        sys.stdout.flush()
        atexit.register(_pulihkan_latar)


def baca_tombol():
    """Membaca satu tombol tanpa perlu Enter. Mengembalikan 'UP', 'DOWN', 'ENTER', atau teks yang diketik.
    Kalau masukan bukan terminal, dipakai input biasa: w/k naik, s/j turun, kosong = Enter."""
    if not sys.stdin.isatty():
        jawaban = input().strip().lower()
        if jawaban == "":
            return "ENTER"
        if jawaban in ("w", "k"):
            return "UP"
        if jawaban in ("s", "j"):
            return "DOWN"
        return jawaban
    fd = sys.stdin.fileno()
    lama = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        tombol = os.read(fd, 1)
        if tombol == b"\x1b":
            # Panah dikirim sebagai ESC [ A / ESC [ B (atau ESC O A / ESC O B). ESC sendiri juga mungkin.
            if select.select([fd], [], [], 0.05)[0]:
                sisa = os.read(fd, 2)
                if sisa in (b"[A", b"OA"):
                    return "UP"
                if sisa in (b"[B", b"OB"):
                    return "DOWN"
            return "ESC"
        if tombol in (b"\r", b"\n"):
            return "ENTER"
        if tombol == b"\x03":
            raise KeyboardInterrupt
        return tombol.decode("utf-8", "ignore")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, lama)


def _sinyal_ukuran(signum, frame):
    UKURAN_BERUBAH.set()


@contextlib.contextmanager
def penjaga_ukuran():
    """Selama layar menunggu tombol atau proses, ukuran layar dijaga. Sinyal perubahan ukuran (SIGWINCH)
    langsung membangunkan penjaga. Kalau ukuran berubah, layar terakhir digambar ulang."""
    berhenti = threading.Event()

    def jaga():
        while not berhenti.is_set():
            UKURAN_BERUBAH.wait(0.3)
            UKURAN_BERUBAH.clear()
            with KUNCI:
                if berhenti.is_set():
                    break
                if LAYAR_TERAKHIR[0] is not None and ukuran_terminal() != UKURAN_TERAKHIR[0]:
                    gambar(LAYAR_TERAKHIR[0])

    penjaga = threading.Thread(target=jaga, daemon=True)
    penjaga.start()
    lama = signal.signal(signal.SIGWINCH, _sinyal_ukuran)
    try:
        yield
    finally:
        berhenti.set()
        UKURAN_BERUBAH.set()  # bangunkan penjaga yang sedang menunggu, supaya berhenti sekarang juga
        penjaga.join(1)
        signal.signal(signal.SIGWINCH, lama)


# ---------- menggambar layar ----------

def gambar(baris, hanya_berubah=False):
    """Menggambar layar. Dengan hanya_berubah, hanya baris yang berubah yang ditulis, jadi tidak berkedip.
    Kalau lebar layar berubah, riwayat dibersihkan lalu layar digambar ulang. Kalau layar lebih pendek
    dari bingkai, bingkai dipotong dari bawah dan bagian atasnya tetap tampil."""
    with KUNCI:
        LAYAR_TERAKHIR[0] = baris
        if not sys.stdout.isatty():
            sys.stdout.write("\n".join(baris) + "\n")
            sys.stdout.flush()
            return
        lebar, tinggi = ukuran = ukuran_terminal()
        lama_ukuran = UKURAN_TERAKHIR[0]
        awalan = ""
        if lama_ukuran is not None and lama_ukuran != ukuran:
            # Ukuran berubah (misalnya keyboard muncul atau hilang). Layar dan riwayatnya dibersihkan, supaya
            # baris yang terdorong ke riwayat tidak muncul lagi di atas bingkai sebagai salinan ganda.
            awalan = "\033[H\033[2J\033[3J"
            TERTULIS[0] = None
        UKURAN_TERAKHIR[0] = ukuran
        if lebar < LEBAR:
            baris = textwrap.wrap(PESAN_SEMPIT, width=max(lebar - 1, 8))
        baris = baris[:max(tinggi, 1)]
        lama = TERTULIS[0]
        if hanya_berubah and lama is not None and len(lama) == len(baris):
            keluar = [f"\033[{nomor};1H\033[K{b}" for nomor, (b, l) in enumerate(zip(baris, lama), start=1) if b != l]
        else:
            keluar = [f"\033[{nomor};1H\033[K{b}" for nomor, b in enumerate(baris, start=1)]
            if len(baris) < tinggi:
                keluar.append(f"\033[{len(baris) + 1};1H\033[J")
        if keluar or awalan:
            sys.stdout.write(awalan + "".join(keluar))
            sys.stdout.flush()
        TERTULIS[0] = list(baris)


def bersihkan_layar():
    """Mengosongkan layar saat sebuah menu atau layar proses dibuka, dan saat kembali dari layar lain.
    Sama seperti Flashmate: tidak dipanggil saat pilihan digeser dengan panah, supaya tidak berkedip."""
    with KUNCI:
        if sys.stdout.isatty():
            sys.stdout.write("\033[H\033[2J\033[3J")
            sys.stdout.flush()
        TERTULIS[0] = None


def warna(teks, gaya):
    if not sys.stdout.isatty():
        return teks
    return f"\033[{gaya}m{teks}\033[0m"


def _sisi(isi):
    return warna("│", ORANYE) + " " + isi + " " + warna("│", ORANYE)


def garis(kiri="├", kanan="┤"):
    return warna(kiri + "─" * DALAM + kanan, ORANYE)


def baris_teks(teks, gaya=TEBAL):
    """Teks rata kiri di dalam bingkai. Teks harus muat dalam TEKS kolom."""
    assert len(teks) <= TEKS, teks
    return _sisi(warna(teks, gaya) + " " * (TEKS - len(teks)))


def baris_kiri_kanan(kiri, kanan):
    """Label rata kiri dan nilai rata kanan, dipakai untuk judul menu utama dan baris angka."""
    sisa = TEKS - len(kiri) - len(kanan)
    assert sisa >= 1, (kiri, kanan)
    return _sisi(warna(kiri, ORANYE) + " " * sisa + warna(kanan, TEBAL))


def baris_pilihan(teks, terpilih):
    """Pilihan rata kiri. Yang terpilih diapit ▶ dan ◀. Yang lain diberi dua spasi
    supaya hurufnya sejajar dengan huruf setelah "▶ "."""
    if terpilih:
        isi, gaya = "▶ " + teks + " ◀", ORANYE
    else:
        isi, gaya = "  " + teks, TEBAL
    assert len(isi) <= TEKS, teks
    return _sisi(warna(isi, gaya) + " " * (TEKS - len(isi)))


def baris_keterangan(teks):
    """Keterangan abu-abu di bawah judul menu. Spasi di depan teks, kalau perlu, ditulis langsung di teks."""
    assert len(teks) <= TEKS, teks
    return _sisi(warna(teks, ABU_ABU) + " " * (TEKS - len(teks)))


def bingkai_pilihan(baris_judul, pilihan, sel, info=None):
    """Layar menu: judul, info perangkat kalau ada, lalu pilihan dengan garis di antaranya.
    Pilihan terpilih diapit ▶ dan ◀."""
    b = [garis("╭", "╮"), baris_judul, garis()]
    if info:
        b.extend(info)
        b.append(garis())
    for nomor, teks in enumerate(pilihan):
        b.append(baris_pilihan(teks, nomor == sel))
        b.append(garis() if nomor < len(pilihan) - 1 else garis("╰", "╯"))
    return b


PERINTAH_BACA_INFO = (
    "getprop ro.product.marketname; getprop ro.product.model; "
    "getprop ro.build.version.incremental; getprop ro.build.version.release; "
    "getprop ro.build.version.security_patch; getprop ro.mi.os.version.beta; "
    "settings get global window_animation_scale; "
    "settings get system miui_home_no_word_model; "
    "settings get global adb_enabled"
)


def baca_su(perintah):
    """Menjalankan perintah lewat su dan mengembalikan baris outputnya. None kalau gagal."""
    try:
        hasil = subprocess.run(["su", "-c", perintah], capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    if hasil.returncode != 0:
        return None
    return (hasil.stdout or "").splitlines()


def bentuk_animasi(nilai):
    try:
        skala = float(nilai)
    except (TypeError, ValueError):
        return "UNKNOWN"
    return {0.0: "FAST", 0.5: "BALANCED", 1.0: "NORMAL"}.get(skala, "CUSTOM")


def bentuk_icon(nilai):
    return {"1": "OFF", "0": "ON"}.get(nilai, "UNKNOWN")


def bentuk_adb(nilai):
    return {"1": "ON", "0": "OFF"}.get(nilai, "UNKNOWN")


def baris_info(label, nilai):
    """Satu baris info perangkat, rata kiri. Label oranye, nilai tebal. Titik dua selalu di kolom yang sama."""
    kepala = f"{label:<10}: "
    nilai = nilai[:TEKS - len(kepala)]
    pad = TEKS - len(kepala) - len(nilai)
    return _sisi(warna(f"{label:<10}", ORANYE) + ": " + warna(nilai, TEBAL) + " " * pad)


def info_perangkat():
    """Tujuh baris info di atas menu utama. Semua nilai dibaca dari HP. Nilai yang tidak terbaca tampil UNKNOWN."""
    keluaran = baca_su(PERINTAH_BACA_INFO) or []
    nilai = [n.strip() for n in (keluaran + [""] * 9)[:9]]
    marketname, model, build, android, patch, beta, animasi, icon, adb = nilai
    perangkat = (marketname or model or "UNKNOWN").upper()
    rom = build.upper() if build else "UNKNOWN"
    if build and beta.lower() == "true":
        rom += " BETA"
    return [
        baris_info("DEVICE", perangkat),
        baris_info("ROM", rom),
        baris_info("ANDROID", android or "UNKNOWN"),
        baris_info("PATCH", patch or "UNKNOWN"),
        baris_info("ANIMATION", bentuk_animasi(animasi)),
        baris_info("ICON", bentuk_icon(icon)),
        baris_info("ADB", bentuk_adb(adb)),
    ]


def pecah_nama(paket):
    """Nama paket dipecah di titik supaya muat di dalam bingkai dan tetap terbaca."""
    baris, sekarang = [], ""
    for bagian in paket.split("."):
        bagian = bagian[:TEKS]
        calon = sekarang + "." + bagian if sekarang else bagian
        if len(calon) <= TEKS:
            sekarang = calon
        else:
            baris.append(sekarang + ".")
            sekarang = bagian
    baris.append(sekarang)
    return baris


def bingkai_proses(judul, selesai, total, ok, gagal, sekarang, status_akhir=None):
    """Layar DELETE atau INSTALL yang sedang berjalan. Setelah selesai atau dibatalkan, status akhir tampil."""
    b = [garis("╭", "╮"), baris_teks(judul), garis()]
    b.append(baris_kiri_kanan("PROGRESS", f"{selesai} / {total}"))
    isi = round(TEKS * selesai / total) if total else TEKS
    b.append(_sisi(warna("█" * isi + "░" * (TEKS - isi), ORANYE)))
    b.append(baris_kiri_kanan(f"OK {ok}", f"FAILED {gagal}"))
    b.append(baris_kiri_kanan("LEFT", str(total - selesai)))
    b.append(garis())
    if status_akhir is None:
        b.append(baris_teks("NOW", ORANYE))
        for bagian in pecah_nama(sekarang):
            b.append(baris_teks(bagian))
        b.append(garis())
        b.append(baris_teks("DO NOT CLOSE TERMUX UNTIL DONE.", ORANYE))
        b.append(baris_teks("CANCEL: PRESS CTRL+C.", ORANYE))
    else:
        b.append(baris_teks(status_akhir))
        b.append(garis())
        b.append(baris_teks("PRESS ENTER TO GO BACK.", ORANYE))
    b.append(garis("╰", "╯"))
    return b


# ---------- perintah root ----------

def jalankan_perintah(perintah):
    """Menjalankan satu perintah sebagai root. True kalau berhasil, False kalau gagal atau su tidak ada."""
    try:
        hasil = subprocess.run(["su", "-c", perintah], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    keluaran = ((hasil.stdout or "") + (hasil.stderr or "")).lower()
    if hasil.returncode != 0:
        return False
    if any(kata in keluaran for kata in ("failure", "error", "exception", "not installed", "doesn't exist",
                                         "not found")):
        return False
    return "success" in keluaran or "installed" in keluaran


def jalankan_tunggal(perintah):
    """Menjalankan satu perintah root untuk pengaturan. Berhasil kalau kode keluarnya 0 dan tidak ada pesan galat.
    Perintah pengaturan biasanya tidak mencetak apa pun saat berhasil, jadi tidak memakai kata 'success'."""
    try:
        hasil = subprocess.run(["su", "-c", perintah], stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return False
    keluaran = ((hasil.stdout or "") + (hasil.stderr or "")).lower()
    if hasil.returncode != 0:
        return False
    return not any(kata in keluaran for kata in ("failure", "error", "exception", "not found", "denied"))


def bingkai_hasil(judul, status, catatan=None, petunjuk="PRESS ENTER TO GO BACK."):
    """Layar hasil untuk perintah tunggal: judul, STATUS, catatan opsional (huruf oranye), dan petunjuk Enter."""
    b = [garis("╭", "╮"), baris_teks(judul), garis(), baris_kiri_kanan("STATUS", status), garis()]
    if catatan:
        b += [baris_teks(catatan, ORANYE), garis()]
    return b + [baris_teks(petunjuk), garis("╰", "╯")]


def jalankan_satu(judul, perintah, catatan=None, setelah_berhasil=None):
    """Menjalankan perintah pengaturan lalu menampilkan STATUS. Catatan hanya tampil kalau berhasil.
    Kalau berhasil dan setelah_berhasil diisi (misalnya reboot), perintah itu dijalankan setelah Enter ditekan.
    Kalau tidak, layar kembali ke menu setelah Enter."""
    bersihkan_layar()
    ok = jalankan_tunggal(perintah)
    jalankan_setelah = ok and setelah_berhasil is not None
    petunjuk = "PRESS ENTER TO REBOOT." if jalankan_setelah else "PRESS ENTER TO GO BACK."
    gambar(bingkai_hasil(judul, "SUCCESS" if ok else "FAILED", catatan if ok else None, petunjuk))
    if sys.stdin.isatty():
        termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    with penjaga_ukuran():
        while baca_tombol() != "ENTER":
            pass
    if jalankan_setelah:
        jalankan_tunggal(setelah_berhasil)


def jalankan_proses(judul, daftar, perintah):
    """Menjalankan perintah untuk setiap paket di daftar, lalu menampilkan hasilnya. Ctrl+C menghentikan proses
    dan paket yang belum diproses tidak dijalankan. Setelah itu tunggu Enter untuk kembali."""
    ok = gagal = 0
    status_akhir = None
    bersihkan_layar()
    try:
        with penjaga_ukuran():
            for paket in daftar:
                gambar(bingkai_proses(judul, ok + gagal, len(daftar), ok, gagal, paket), hanya_berubah=True)
                if jalankan_perintah(perintah.format(paket)):
                    ok += 1
                else:
                    gagal += 1
            status_akhir = "FINISHED"
    except KeyboardInterrupt:
        status_akhir = "CANCELLED"
    gambar(bingkai_proses(judul, ok + gagal, len(daftar), ok, gagal, "", status_akhir), hanya_berubah=True)
    if sys.stdin.isatty():
        termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)  # tombol yang ditekan saat proses tidak ikut terbaca
    with penjaga_ukuran():
        while baca_tombol() != "ENTER":
            pass


# ---------- menu ----------

def pilih_menu(baris_judul, pilihan, info=None):
    """Pilihan dengan panah atas-bawah, Enter memilih. Mengembalikan nomor pilihan yang dipilih."""
    sel = 0
    sembunyikan_kursor()
    bersihkan_layar()
    while True:
        gambar(bingkai_pilihan(baris_judul, pilihan, sel, info), hanya_berubah=True)
        with penjaga_ukuran():
            tombol = baca_tombol()
        if tombol == "UP":
            sel = (sel - 1) % len(pilihan)
        elif tombol == "DOWN":
            sel = (sel + 1) % len(pilihan)
        elif tombol == "ENTER":
            return sel


def menu_hos(nama, daftar):
    """Menu DELETE, INSTALL, EXIT untuk satu region. Daftar paket diberikan langsung, supaya HOS GLOBAL di
    POCO APP dan HOS GLOBAL di REDMI APP masing-masing memakai daftarnya sendiri."""
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", nama), MENU_HOS)
        if sel == 0:
            jalankan_proses(f"DELETE - {nama}", daftar, PERINTAH_DELETE)
        elif sel == 1:
            jalankan_proses(f"INSTALL - {nama}", daftar, PERINTAH_INSTALL)
        else:
            return


def menu_poco():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "POCO APP"), MENU_POCO)
        if sel < len(MENU_POCO) - 1:
            menu_hos(MENU_POCO[sel], DAFTAR_HOS[MENU_POCO[sel]])
        else:
            return


def menu_redmi():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "REDMI APP"), MENU_REDMI)
        if sel == 0:
            menu_hos("HOS GLOBAL", LIST_REDMI_HOS_GLOBAL)
        else:
            return


def menu_debloat():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "DEBLOAT & RESTORE"), MENU_DEBLOAT)
        if sel == 0:
            menu_poco()
        elif sel == 1:
            menu_redmi()
        else:
            return


def menu_home_icon():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "HOME ICON LABELS"), MENU_HOME_ICON)
        if sel == 0:
            jalankan_satu("TURN OFF - HOME ICON LABELS", PERINTAH_HOME_ICON_DISABLE)
        elif sel == 1:
            jalankan_satu("TURN ON - HOME ICON LABELS", PERINTAH_HOME_ICON_ENABLE)
        else:
            return


def menu_animation():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "ANIMATION SCALE"), MENU_ANIMATION)
        if sel < len(MENU_ANIMATION) - 1:
            nama = MENU_ANIMATION[sel]
            jalankan_satu(f"{nama} - ANIMATION SCALE", PERINTAH_ANIMATION[nama])
        else:
            return


# USB DEBUG: dua perintah root, satu untuk menyalakan ADB dan satu untuk mematikannya.
MENU_USB_DEBUG = ["TURN ON", "TURN OFF", "EXIT"]
PERINTAH_USB_DEBUG_ON = ("settings put global development_settings_enabled 0 && "
                         "settings put global adb_enabled 1 && setprop persist.sys.usb.config mtp,adb")
PERINTAH_USB_DEBUG_OFF = "settings put global adb_enabled 0 && setprop persist.sys.usb.config mtp"


def menu_usb_debug():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "USB DEBUG"), MENU_USB_DEBUG)
        if sel == 0:
            jalankan_satu("TURN ON - USB DEBUG", PERINTAH_USB_DEBUG_ON)
        elif sel == 1:
            jalankan_satu("TURN OFF - USB DEBUG", PERINTAH_USB_DEBUG_OFF)
        else:
            return


# HOS FEATURES: menu di menu utama. Setiap pilihan HOS membuka layarnya sendiri dengan keterangannya.
MENU_HOS_FEATURES = ["HOS 2 & 3", "HOS 4", "EXIT"]
KETERANGAN_HOS = {
    "HOS 2 & 3": ["HOS 2 & 3 : Adv. Textures &", "            Stacked Recents"],
    "HOS 4": ["HOS 4     : Adv. Textures &", "            Visual Style"],
}
MENU_HOS_TURN = ["TURN ON", "EXIT"]
# Dua perintah setprop, dijalankan lewat su -c seperti perintah lain. Berlaku setelah HP di-reboot.
PERINTAH_HOS_TURN_ON = ("setprop persist.sys.computility.cpulevel 6 && "
                        "setprop persist.sys.computility.gpulevel 6")
PERINTAH_REBOOT = "reboot"
CATATAN_REBOOT = "REBOOT PHONE TO APPLY CHANGES."


def baris_keterangan_hos(*nama):
    return [baris_keterangan(t) for n in nama for t in KETERANGAN_HOS[n]]


def menu_hos_turn(nama):
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", nama), MENU_HOS_TURN, baris_keterangan_hos(nama))
        if sel == 0:
            jalankan_satu(f"TURN ON - {nama}", PERINTAH_HOS_TURN_ON, CATATAN_REBOOT, PERINTAH_REBOOT)
        else:
            return


def menu_hos_features():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "HOS FEATURES"), MENU_HOS_FEATURES,
                         baris_keterangan_hos("HOS 2 & 3", "HOS 4"))
        if sel == 0:
            menu_hos_turn("HOS 2 & 3")
        elif sel == 1:
            menu_hos_turn("HOS 4")
        else:
            return


def menu_utama():
    while True:
        sel = pilih_menu(baris_kiri_kanan("XIAOMI TOOLKIT", "MAIN MENU"), MENU_UTAMA, info_perangkat())
        if sel == 0:
            menu_debloat()
        elif sel == 1:
            menu_home_icon()
        elif sel == 2:
            menu_animation()
        elif sel == 3:
            menu_hos_features()
        elif sel == 4:
            menu_usb_debug()
        else:
            return


def pindah_kursor_ke_bawah():
    """Saat keluar, bingkai terakhir dicetak penuh dari atas, lalu prompt shell muncul di baris kosong di
    bawahnya. Kalau layar lebih pendek dari bingkai (keyboard muncul), bagian atas bingkai masuk ke riwayat
    terminal dan tetap ada setelah keyboard ditutup. Layar dan riwayat dibersihkan dulu, jadi tidak ada salinan ganda."""
    if not sys.stdout.isatty() or not LAYAR_TERAKHIR[0]:
        return
    lebar = ukuran_terminal()[0]
    if lebar < LEBAR:
        sys.stdout.write("\r\n")
    else:
        sys.stdout.write("\033[H\033[2J\033[3J" + "".join(b + "\r\n" for b in LAYAR_TERAKHIR[0]))
    sys.stdout.flush()


def main():
    gema_mati()
    pasang_latar_layar()
    atexit.register(gema_pulihkan)
    atexit.register(tampilkan_kursor)
    atexit.register(pindah_kursor_ke_bawah)
    try:
        menu_utama()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
