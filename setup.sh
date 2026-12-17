#!/bin/sh
# Pemasangan awal Xiaomi Toolkit di Termux, tampil seperti installer Flashmate-Tool.
# Diunduh dan dijalankan dari README: sh setup-xiaomi.sh
# Output mentah pkg, git, dan curl masuk ke log, tidak tampil di layar.
# Teks layar mengikuti bahasa perangkat: Indonesia jika bahasa perangkat Indonesia, selain itu English.

LOG="$HOME/xiaomi-setup.log"
JUMLAH=7
# Lebar tampilan tetap 40 kolom. Kalau layar HP lebih sempit, tulisan diperkecil lewat cubit Termux.
ukur_lebar() {
  echo 40
}
ORANYE='\033[1;38;5;208m'
PUTIH='\033[1;37m'
ABU='\033[90m'
ORANYE_REDUP='\033[38;5;130m'
HIJAU='\033[1;32m'
MERAH='\033[1;31m'
RESET='\033[0m'
FONT_URL="https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.zip"
FONT_COBA=5
FONT_NAMA_ZIP="JetBrainsMonoNerdFont-Regular.ttf"
# Kalau ada pertanyaan tentang file konfigurasi, pakai file yang sudah ada.
# Tanpa ini, pemasangan berhenti menunggu jawaban yang tidak tampil di layar.
OPSI="-o Dpkg::Options::=--force-confold -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-unsafe-io"
export DEBIAN_FRONTEND=noninteractive

# detect_bahasa: aturan yang sama dengan installer Flashmate-Tool.
# Urutan: persist.sys.locale, ro.product.locale, LC_ALL, LANG. Nilai pertama yang tidak kosong menentukan.
# Awalan id atau in (Android lama) berarti Indonesia. Selain itu English.
detect_bahasa() {
  for nilai in "$(getprop persist.sys.locale 2>/dev/null)" "$(getprop ro.product.locale 2>/dev/null)" "$LC_ALL" "$LANG"; do
    case "$nilai" in
      "") ;;
      id|id[-_.@]*|in|in[-_.@]*) echo id; return ;;
      *) echo en; return ;;
    esac
  done
  echo en
}
BAHASA=$(detect_bahasa)

# t <teks Indonesia> <teks English>: pilih teks sesuai BAHASA
t() {
  if [ "$BAHASA" = id ]; then printf '%s' "$1"; else printf '%s' "$2"; fi
}

# Kursor disembunyikan selama pemasangan supaya tidak berkedip.
# Kursor dimunculkan lagi saat keluar, termasuk saat Ctrl+C atau gagal.
pulihkan_kursor() { printf '\033[?25h'; }
# PENJAGA_PID: proses latar yang menjaga layar akhir (lihat penjaga_selesai). Dihentikan saat keluar.
PENJAGA_PID=""
bersihkan_saat_keluar() {
  [ -n "$PENJAGA_PID" ] && kill "$PENJAGA_PID" 2>/dev/null
  pulihkan_kursor
  if [ -t 1 ]; then printf '\033]111\007'; fi
}
trap bersihkan_saat_keluar EXIT
trap 'exit 1' INT TERM
printf '\033[?25l'
# Latar layar abu-abu gelap, supaya beda dengan bar tombol Termux yang tetap hitam.
if [ -t 1 ]; then printf '\033]11;#3a3a3a\007'; fi

# ulang <jumlah> <teks>: cetak teks sebanyak jumlah yang diminta
ulang() {
  i=0
  while [ "$i" -lt "$1" ]; do
    printf '%s' "$2"
    i=$((i + 1))
  done
}

# label <nomor langkah>: teks setiap langkah, mengikuti BAHASA.
label() {
  case "$1" in
    1) t "Cek Termux dan root" "Check Termux and root" ;;
    2) t "Perbarui daftar paket" "Update package list" ;;
    3) t "Pasang git dan python" "Install git and python" ;;
    4) t "Unduh xiaomi_toolkit" "Download xiaomi_toolkit" ;;
    5) t "Pasang font JetBrainsMono" "Install JetBrainsMono font" ;;
    6) t "Atur bar tombol Termux" "Set Termux key bar" ;;
    7) t "Siap dijalankan" "Ready to run" ;;
  esac
}

# persen_font: persen unduh font, dibaca dari berkas yang ditulis fontunduh.py.
# Kosong jika belum ada. Maksimal 99 sampai unduhan selesai.
persen_font() {
  if [ -f "$HOME/.xiaomi-persen-font" ]; then
    cat "$HOME/.xiaomi-persen-font"
  fi
}

# BARIS_MAKS: jumlah baris yang muat di layar (0 = tanpa batas, kalau tinggi layar tidak terbaca).
# Baris yang melewati batas tidak ditulis, jadi kalau keyboard muncul bingkai dipotong dari bawah
# dan bagian atasnya tetap tampil. Saat keyboard ditutup, gambar berikutnya menulis bingkai utuh lagi.
BARIS_MAKS=0
BARIS_TERTULIS=0

# cetak_baris <isi>: tulis satu baris bingkai dalam satu kali tulis. Baris dihapus dan diisi ulang bersamaan,
# jadi tidak pernah tampil kosong sesaat saat layar digambar ulang.
cetak_baris() {
  BARIS_TERTULIS=$((BARIS_TERTULIS + 1))
  if [ "$BARIS_MAKS" -gt 0 ] && [ "$BARIS_TERTULIS" -gt "$BARIS_MAKS" ]; then
    return 0
  fi
  printf '\033[K%b\n' "$1"
}

# layar_ukuran: "baris kolom" dari terminal. Kosong kalau tidak ada terminal.
layar_ukuran() {
  { stty size </dev/tty; } 2>/dev/null
}

# layar_cukup: bingkai muat kalau kolomnya sama dengan lebar bingkai atau lebih. Tinggi tidak diperiksa:
# bingkai yang lebih tinggi dari layar dipotong dari bawah (lihat BARIS_MAKS). Tanpa terminal, selalu cukup.
layar_cukup() {
  u=$(layar_ukuran)
  [ -n "$u" ] || return 0
  [ "${u#* }" -ge "$(ukur_lebar)" ]
}

PESAN_UKURAN=""

# gambar_pesan_sempit: layar terlalu kecil untuk bingkai, jadi yang tampil hanya pesan.
# Pesan digambar ulang hanya kalau ukuran layar berubah, supaya tidak berkedip.
gambar_pesan_sempit() {
  u=$(layar_ukuran)
  [ "$u" = "$PESAN_UKURAN" ] && return 0
  PESAN_UKURAN=$u
  lebar_pesan=$(( ${u#* } - 1 ))
  [ "$lebar_pesan" -ge 8 ] || lebar_pesan=8
  pesan=$(t "Tulisan terlalu besar. Perkecil tulisan dengan cubit, lalu layar akan digambar ulang otomatis." \
    "Text is too big. Pinch to make it smaller, and the screen will redraw by itself.")
  printf '\033[H\033[J'
  printf '%s\n' "$pesan" | fold -s -w "$lebar_pesan" 2>/dev/null || printf '%s\n' "$pesan"
}

# baris_frame <teks> <warna>: satu baris teks di dalam bingkai, rata kiri dengan satu spasi.
baris_frame() {
  pad=$((dalam - 1 - ${#1}))
  [ "$pad" -ge 0 ] || pad=0
  cetak_baris "${ORANYE}│${RESET} ${2}${1}${RESET}$(ulang $pad ' ')${ORANYE}│${RESET}"
}

# gambar <langkah aktif> <mode: jalan|gagal|selesai> [detik]
# Layar dibingkai seperti installer Flashmate-Tool, lebar 40 kolom. Gambar ditulis di atas gambar sebelumnya
# (kursor ke pojok kiri atas), tidak dibersihkan dulu, supaya layar tidak berkedip.
# Setiap langkah tampil dengan penanda di kiri: [OK] selesai, [>>] berjalan, [  ] belum, [XX] gagal, [!!] dilewati.
gambar() {
  aktif=$1
  mode=$2
  detik=${3:-0}
  if ! layar_cukup; then
    gambar_pesan_sempit
    return 0
  fi
  PESAN_UKURAN=""
  LEBAR=$(ukur_lebar)
  dalam=$((LEBAR - 2))
  u=$(layar_ukuran)
  tinggi=${u% *}
  if [ -n "$tinggi" ] && [ "$tinggi" -gt 0 ] 2>/dev/null; then
    BARIS_MAKS=$(( tinggi - 1 ))
    [ "$BARIS_MAKS" -ge 1 ] || BARIS_MAKS=1
  else
    BARIS_MAKS=0
  fi
  BARIS_TERTULIS=0
  # Persen hanya untuk langkah 5 (unduh font), karena hanya langkah itu yang bisa dihitung dari berkas unduhan.
  persen=""
  if [ "$mode" = jalan ] && [ "$aktif" -eq 5 ]; then
    persen=$(persen_font)
  fi
  frac=${persen:-0}
  judul_kanan=$(t PEMASANGAN INSTALLATION)

  printf '\033[H'
  cetak_baris "${ORANYE}╭$(ulang $dalam '─')╮${RESET}"
  cetak_baris "${ORANYE}│${RESET} ${ORANYE}XIAOMI TOOLKIT${RESET}$(ulang $((dalam - 16 - ${#judul_kanan})) ' ')${PUTIH}${judul_kanan}${RESET} ${ORANYE}│${RESET}"
  cetak_baris "${ORANYE}├$(ulang $dalam '─')┤${RESET}"

  i=1
  while [ "$i" -le "$JUMLAH" ]; do
    teks=$(label "$i")
    # Tulisan di kanan: [OK] = selesai, [>>] = persen langkah (kalau ada), [  ] = kosong.
    kanan=""
    kanan_warna=""
    if [ "$i" -eq 5 ] && [ "${FONT_DILEWATI:-0}" = 1 ]; then
      tanda="${ORANYE}[!!]${RESET}"
      isi="${PUTIH}${teks}${RESET}"
    elif [ "$i" -lt "$aktif" ] || { [ "$i" -eq "$aktif" ] && [ "$mode" = selesai ]; }; then
      tanda="${HIJAU}[OK]${RESET}"
      isi="${PUTIH}${teks}${RESET}"
      kanan=$(t "selesai" "done")
      kanan_warna=$HIJAU
    elif [ "$i" -eq "$aktif" ] && [ "$mode" = gagal ]; then
      tanda="${MERAH}[XX]${RESET}"
      isi="${PUTIH}${teks}${RESET}"
    elif [ "$i" -eq "$aktif" ]; then
      tanda="${ORANYE}[>>]${RESET}"
      isi="${PUTIH}${teks}${RESET}"
      if [ "$mode" = jalan ] && [ -n "$persen" ]; then
        kanan="${persen}%"
        kanan_warna=$ORANYE
      fi
    else
      tanda="${ORANYE_REDUP}[  ]${RESET}"
      isi="${ORANYE_REDUP}${teks}${RESET}"
    fi
    # Tulisan kanan hanya dipasang kalau muat: satu spasi di kiri, satu spasi di kanan sebelum bingkai.
    if [ -n "$kanan" ] && [ $((dalam - 7 - ${#teks} - ${#kanan})) -ge 1 ]; then
      pad=$((dalam - 7 - ${#teks} - ${#kanan}))
      cetak_baris "${ORANYE}│${RESET} ${tanda} ${isi}$(ulang $pad ' ')${kanan_warna}${kanan}${RESET} ${ORANYE}│${RESET}"
    else
      pad=$((dalam - 6 - ${#teks}))
      cetak_baris "${ORANYE}│${RESET} ${tanda} ${isi}$(ulang $pad ' ')${ORANYE}│${RESET}"
    fi
    i=$((i + 1))
  done

  cetak_baris "${ORANYE}├$(ulang $dalam '─')┤${RESET}"

  if [ "$mode" = selesai ]; then
    pct=100
  else
    pct=$(( ((aktif - 1) * 100 + frac) / JUMLAH ))
  fi
  lbl_pct=$(t "Keseluruhan" "Overall")
  pct_teks="${pct}%"
  spasi_pct=$((dalam - 2 - ${#lbl_pct} - ${#pct_teks}))
  barlebar=$((dalam - 2))
  isi_bar=$(( pct * barlebar / 100 ))
  bar=""
  j=0
  while [ "$j" -lt "$barlebar" ]; do
    if [ "$j" -lt "$isi_bar" ]; then
      bar="${bar}${ORANYE}█${RESET}"
    else
      bar="${bar}${ABU}░${RESET}"
    fi
    j=$((j + 1))
  done
  cetak_baris "${ORANYE}│${RESET} ${ORANYE_REDUP}${lbl_pct}${RESET}$(ulang $spasi_pct ' ')${PUTIH}${pct_teks}${RESET} ${ORANYE}│${RESET}"
  cetak_baris "${ORANYE}│${RESET} ${bar} ${ORANYE}│${RESET}"

  cetak_baris "${ORANYE}├$(ulang $dalam '─')┤${RESET}"
  case "$mode" in
    jalan)
      baris_frame "$(t "Berjalan ${detik} detik" "Running ${detik} seconds")" "$ORANYE_REDUP"
      baris_frame "$(t "Jangan tutup Termux sebelum selesai." "Do not close Termux until it finishes.")" "$ORANYE_REDUP" ;;
    gagal)
      baris_frame "$(t "Pemasangan gagal." "Installation failed.")" "$MERAH"
      baris_frame "$(t "Log: ~/xiaomi-setup.log" "Log: ~/xiaomi-setup.log")" "$ORANYE_REDUP" ;;
    selesai)
      if [ "${FONT_DILEWATI:-0}" = 1 ]; then
        baris_frame "$(t "Selesai, font dilewati." "Finished, font skipped.")" "$PUTIH"
      else
        baris_frame "$(t "Pemasangan selesai." "Installation finished.")" "$PUTIH"
      fi
      baris_frame "$(t "Tutup Termux lalu buka lagi," "Close Termux and open it again,")" "$PUTIH"
      baris_frame "$(t "supaya bar tombol baru tampil." "so the new key bar appears.")" "$PUTIH"
      baris_frame "$(t "Tekan Enter untuk membuka menu." "Press Enter to open the menu.")" "$ORANYE_REDUP" ;;
  esac
  cetak_baris "${ORANYE}╰$(ulang $dalam '─')╯${RESET}"
  printf '\033[J'
}

# jalankan <langkah> <fungsi>: jalankan fungsi di latar dan gambar layar tiap detik sampai selesai.
# Output fungsi masuk ke log, bukan ke layar. Kembali dengan kode keluar fungsi itu.
jalankan() {
  mulai=$(date +%s)
  echo "[$(date +%H:%M:%S)] langkah $1 mulai" >> "$LOG"
  "$2" >> "$LOG" 2>&1 &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    gambar "$1" jalan $(( $(date +%s) - mulai ))
    sleep 1
  done
  wait "$pid"
  st=$?
  if [ "$st" -eq 0 ]; then hasil=selesai; else hasil=gagal; fi
  echo "[$(date +%H:%M:%S)] langkah $1 $hasil ($(( $(date +%s) - mulai )) detik)" >> "$LOG"
  return "$st"
}

# gagal <langkah>: tampilkan langkah yang gagal di dalam bingkai, lalu keluar. Tidak ada teks di luar bingkai.
gagal() {
  gambar "$1" gagal 0
  exit 1
}

# langkah_cek: Termux harus ada, dan root harus sudah diberi izin lewat su.
langkah_cek() {
  command -v pkg >/dev/null 2>&1 || return 1
  su -c id >/dev/null 2>&1 || return 1
}

# langkah_index: perbarui daftar paket Termux.
langkah_index() {
  pkg update -y $OPSI
}

# langkah_alat: pasang git dan python. git dipakai untuk mengunduh xiaomi_toolkit, python untuk menjalankannya.
langkah_alat() {
  pkg install -y $OPSI git python
}

# langkah_repo: ambil atau perbarui repo xiaomi_toolkit.
# Kalau folder ada tapi bukan repo git, folder itu dipindah dulu (tidak dihapus).
# Kalau "git pull" gagal, folder disamakan dengan GitHub lewat "git reset --hard origin/main".
langkah_repo() {
  if [ -d "$HOME/xiaomi_toolkit/.git" ]; then
    git -C "$HOME/xiaomi_toolkit" pull --ff-only && return 0
    git -C "$HOME/xiaomi_toolkit" fetch origin && git -C "$HOME/xiaomi_toolkit" reset --hard origin/main
    return
  fi
  if [ -e "$HOME/xiaomi_toolkit" ]; then
    mv "$HOME/xiaomi_toolkit" "$HOME/xiaomi_toolkit-lama-$(date +%s)" || return 1
  fi
  git clone https://github.com/skypin969/xiaomi_toolkit "$HOME/xiaomi_toolkit"
}

# langkah_font: unduh font JetBrainsMono langkah 5. Dicoba sampai FONT_COBA kali.
# Kalau semua percobaan gagal, font dilewati dan pemasangan tetap dianggap selesai.
langkah_font() {
  if [ -f "$HOME/.termux/font.ttf" ]; then
    echo "$(t "Font sudah ada, dilewati." "Font already exists, skipped.")"
    return 0
  fi
  mkdir -p "$HOME/.termux" || return 1
  rm -f "$HOME/jbm.zip" "$HOME/.xiaomi-coba"
  coba=1
  while [ "$coba" -le "$FONT_COBA" ]; do
    if [ "$coba" -gt 1 ]; then
      echo "$coba" > "$HOME/.xiaomi-coba"
      sleep 3
    fi
    if python3 "$HOME/xiaomi_toolkit/fontunduh.py" "$FONT_URL" "$FONT_NAMA_ZIP" \
         "$HOME/.termux/font.ttf" "$HOME/.xiaomi-persen-font"; then
      rm -f "$HOME/.xiaomi-coba" "$HOME/.xiaomi-persen-font"
      return 0
    fi
    coba=$((coba + 1))
  done
  rm -f "$HOME/.xiaomi-coba" "$HOME/.xiaomi-persen-font"
  return 1
}

# jalankan_font: langkah 5. Kalau gagal, font dilewati dan langkah berikutnya tetap jalan.
jalankan_font() {
  if ! jalankan 5 langkah_font; then
    FONT_DILEWATI=1
  fi
}

# langkah_bar: bar tombol Termux berisi ↑, ENTER, dan ↓ di baris pertama, CTRL dan HAPUS di baris kedua.
# Sama dengan bar di Flashmate-Tool.
langkah_bar() {
  mkdir -p "$HOME/.termux" || return 1
  f="$HOME/.termux/termux.properties"
  touch "$f" || return 1
  grep -v '^[[:space:]]*extra-keys[[:space:]]*=' "$f" > "$f.tmp" || true
  echo "extra-keys = [[{key: '', display: ''},{key: UP},{key: '', display: ''},{key: ENTER, display: ENTER},{key: '', display: ''},{key: DOWN},{key: '', display: ''}],['CTRL',{key: '', display: ''},{key: '', display: ''},{key: '', display: ''},{key: '', display: ''},{key: '', display: ''},{key: BKSP, display: HAPUS}]]" >> "$f.tmp"
  mv "$f.tmp" "$f"
  termux-reload-settings >> "$LOG" 2>&1
  echo "bar: termux-reload-settings kode $?" >> "$LOG"
  grep '^extra-keys' "$f" >> "$LOG" 2>&1
}

# langkah_siap: pastikan skrip utama ada sebelum pemasangan dianggap selesai.
langkah_siap() {
  [ -f "$HOME/xiaomi_toolkit/xiaomi_toolkit.py" ]
}

# penjaga_selesai: dijalankan di latar saat layar akhir tampil, sampai Enter ditekan. Ukuran layar dicek tiap
# 0,3 detik. Kalau berubah (misalnya dicubit), layar akhir digambar ulang tanpa perlu menekan tombol.
penjaga_selesai() {
  ukuran_awal=$(layar_ukuran)
  while :; do
    sleep 0.3 2>/dev/null || sleep 1
    u=$(layar_ukuran)
    if [ "$u" != "$ukuran_awal" ]; then
      ukuran_awal=$u
      gambar "$JUMLAH" selesai
    fi
  done
}

: > "$LOG"
# Pesan error dari perintah yang dijalankan layar masuk ke log, bukan ke layar.
exec 2>>"$LOG"
printf '\033[H\033[2J\033[3J'
gambar 1 jalan 0
jalankan 1 langkah_cek || gagal 1
jalankan 2 langkah_index || gagal 2
jalankan 3 langkah_alat || gagal 3
jalankan 4 langkah_repo || gagal 4
jalankan_font
jalankan 6 langkah_bar || gagal 6
jalankan 7 langkah_siap || gagal 7
gambar "$JUMLAH" selesai
# Layar akhir dijaga sampai Enter ditekan: kalau ukurannya berubah, layar akhir digambar ulang.
penjaga_selesai &
PENJAGA_PID=$!
# Reload bar diulang setelah layar selesai muncul, supaya bar baru tampil tanpa menutup Termux.
for i in 1 2 3; do
  sleep 1
  termux-reload-settings >> "$LOG" 2>&1
  echo "bar: reload ulang $i kode $?" >> "$LOG"
done
read -r _
kill "$PENJAGA_PID" 2>/dev/null
wait "$PENJAGA_PID" 2>/dev/null
PENJAGA_PID=""
exec python3 "$HOME/xiaomi_toolkit/xiaomi_toolkit.py"
