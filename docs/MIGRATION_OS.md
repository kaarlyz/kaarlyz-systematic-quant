# Panduan Pindah Distro Linux / Ganti OS

Dokumen ini dibuat sebagai checklist lengkap agar **seluruh aset riset, EA, indikator, dan environment** aman saat pindah distro Linux atau berpindah ke Windows.

---

## 1. Apa Saja yang Masuk GitHub vs Perlu Backup Manual?

GitHub **memiliki batas file 100 MB per file** (dan kurang cocok menyimpan cache Wine atau file HTML laporan puluhan MB). Oleh karena itu `.gitignore` menyaring file berat & rahasia.

### A. Otomatis Aman di GitHub
- Semua kode Python (`src/`, `research/`), sudah bebas token/login/path user hardcoded.
- Semua source EA MetaTrader 5 (`experts/*.mq5`) dan preset (`experts/presets/*.set`).
- Semua indikator TradingView (`indicators/tradingview/*.pine`) & Indie (`indicators/takeprofit_indie/*.py`).
- Dokumen riset PDF (`docs/*.pdf`) dan dokumentasi Markdown (`README.md`, `docs/*.md`).
- Grafik equity PNG hasil backtest (`reports/**/*.png`).
- Source code video motion graphics Remotion (`video/src/`, `video/public/`, `package.json`).

### B. WAJIB Backup Manual ke Flashdisk / SSD Eksternal / Cloud (JANGAN di-push ke GitHub publik)
1. **Dataset historis besar (ter-gitignore):**
   - `data/xauusd_m1_5years.jsonl` (`~183 MB`)
   - Data export Exness di prefix Wine lama: `~/.wine-mt5/drive_c/users/<USER>/AppData/Roaming/MetaQuotes/Terminal/Common/Files/exness_ustec_m1.csv` (`~39 MB`) dan `exness_xau_m1.csv` (`~60 MB`)
2. **Video MP4 jadi & laporan HTML mentah (jika masih ingin disimpan):**
   - `video/out/kafx-polan-strategy.mp4` (`~19 MB`)
   - `reports/**/*.htm` (`~188 MB` total)
3. **Kredensial & Rahasia Pribadi:**
   - File `.env` lokal (berisi `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, login broker jika dipakai)
   - Login, password, dan nomor server akun MT5 (Exness / VT Markets / The 5ers)
4. **Konfigurasi tambahan di HOME (opsional):**
   - `~/.gemini/` jika ingin memindahkan konfigurasi agent/skills (mis. skill Remotion/3D/Antigravity)
   - Prefix `~/.wine-mt5` (opsional, lebih bersih install ulang MT5 di distro baru lalu copy `.mq5` & `.set`)

---

## 2. Setup Ulang di Distro Linux Baru (Arch/CachyOS, Ubuntu/Debian, Fedora)

### Langkah 1 — Install Tools Dasar
- **Arch / CachyOS:**
  ```bash
  sudo pacman -S --needed git python nodejs npm wine
  ```
- **Ubuntu / Debian:**
  ```bash
  sudo apt update && sudo apt install -y git python3 python3-venv python3-pip nodejs npm wine
  ```
- **Fedora:**
  ```bash
  sudo dnf install -y git python3 python3-pip nodejs npm wine
  ```

### Langkah 2 — Clone Repo & Setup Python Environment
```bash
git clone <URL_REPO_GITHUB_KAMU> quant
cd quant

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env lalu isi TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, dll jika dipakai
```

### Langkah 3 — Setup MetaTrader 5 & Compile EA
- **Jika di Linux (Wine):**
  1. Download installer resmi `mt5setup.exe` dari broker (Exness / VT Markets).
  2. Install ke prefix khusus agar rapi:
     ```bash
     WINEPREFIX=~/.wine-mt5 wine mt5setup.exe
     ```
  3. Di MT5, klik `File -> Open Data Folder`, lalu copy:
     - `experts/*.mq5` -> `MQL5/Experts/`
     - `experts/presets/*.set` -> `MQL5/Presets/` dan `MQL5/Profiles/Tester/`
  4. Buka **MetaEditor** (`F4` dari MT5), buka masing-masing `.mq5` yang ingin dipakai, lalu tekan **`F7` (Compile)** untuk menghasilkan `.ex5`.
- **Jika pindah ke Windows:**
  1. Install MT5 native seperti biasa.
  2. Copy `experts/*.mq5` ke `MQL5\Experts\` dan `experts/presets/*.set` ke `MQL5\Presets\` & `MQL5\Profiles\Tester\`, lalu tekan **`F7`** di MetaEditor.
  3. Python scripts (`src/config.py` & `research/paths.py`) sudah otomatis mendeteksi `%APPDATA%\MetaQuotes\Terminal\Common\Files` di Windows!

### Langkah 4 — Restore Dataset Offline (Untuk Script `research/`)
Jika ingin menjalankan backtest Python di `research/`:
```bash
# Kembalikan file dari backup flashdisk/drive:
cp /path/backup/xauusd_m1_5years.jsonl data/
# Opsional: taruh exness_ustec_m1.csv & exness_xau_m1.csv di data/ atau MT5 Common/Files
```
Lalu jalankan contoh:
```bash
python3 research/research_m1_70wr.py
```

### Langkah 5 — TradingView Pine Script
Script tersimpan di akun TradingView cloud, namun jika perlu import ulang:
1. Buka chart `NAS100` / `XAUUSD` di TradingView.
2. Buka **Pine Editor** -> copy-paste isi `indicators/tradingview/kafx_pola_n_pro70_v7.pine` (atau `kafx_pola_n_blueprint_v6.pine`).
3. Klik **Add to chart** (pastikan indikator lama sudah dihapus agar menempel `overlay=true` di pane utama).

### Langkah 6 — Video Motion Graphics Remotion (`video/`)
Jika ingin edit atau render ulang video 2 menit:
```bash
cd video
npm install
npx remotion studio      # preview interaktif di browser
npx remotion render KafxPola120 out/kafx-polan-strategy.mp4
```

---

## 3. Cara Upload Pertama Kali ke GitHub (Dari Mesin Sekarang Sebelum Hapus OS)

1. Buat repository baru di GitHub (disarankan **Private** jika tidak ingin strategi/kode riset terbuka ke publik, atau **Public** jika memang untuk portofolio). Jangan centang "Add README" agar tidak konflik.
2. Set identitas git (sekali saja):
   ```bash
   git config --global user.name "kaarlyz"
   git config --global user.email "email-github-kamu@example.com"
   ```
3. Push dari folder `/home/vallencia/Projects/quant`:
   ```bash
   cd /home/vallencia/Projects/quant
   git branch -M main
   git remote add origin https://github.com/kaarlyz/<NAMA_REPO>.git
   git push -u origin main
   ```
   *(Saat diminta password oleh Git HTTPS, gunakan **Personal Access Token (PAT)** GitHub — bukan password login akun — atau setup SSH key).*
