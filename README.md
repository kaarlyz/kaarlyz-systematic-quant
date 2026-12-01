# KAFX Pola N Quantitative Suite (Blueprint & Pro70)

Ekosistem strategi trading sistematis **Pola N Baku + Expired Rule** dan pengembangan lanjutannya **Pro70**, mencakup indikator TradingView (Pine v6) & TakeProfit (Indie v5), Expert Advisor MetaTrader 5 (MQL5), mesin Paper Trading & Telegram Scanner (Python), script riset kuantitatif, laporan hasil uji, serta source video motion graphics Remotion.

---

## Struktur Direktori

```text
.
├── indicators/
│   ├── tradingview/
│   │   ├── kafx_pola_n_pro70_v7.pine       # Indikator Pine v6 terbaru (Clean plotshape + Brutalist HUD)
│   │   ├── kafx_pola_n_blueprint_v6.pine   # Pine v6.2 Live Cockpit (Auto-detect multi-aset + 9-row HUD)
│   │   └── kafx_pola_n_v6.pine             # Versi awal Pine v6 (Breakout N + Filter Sesi)
│   └── takeprofit_indie/
│       └── kafx_pola_n_blueprint_indie.py  # Port indikator Blueprint untuk platform TakeProfit (Indie v5)
│
├── experts/                                # Expert Advisors MetaTrader 5 (.mq5) & preset (.set)
│   ├── KAFX_PolaN_UangJajan_EA.mq5         # EA produksi multi-mode (IDR Lock/Trail & Blueprint R-mode)
│   ├── KAFX_PolaN_Pro70_Test.mq5           # EA riset & eksekusi Pro70 (TrendFilter TF4, BE/Trail R-based)
│   ├── PolaN_Baku_EA.mq5                   # EA SOP Blueprint Baku murni (RR 1:1.5, Straddle OCO)
│   ├── PolaN_PropFirm_Guardian.mq5         # EA khusus aturan Prop Firm (Hard Risk Cap & Circuit Breaker)
│   ├── PolaN_DataBridge.mq5                # Streamer CSV realtime MT5 -> Python Paper Engine
│   ├── The5ers_SpreadMonitor.mq5           # Scanner spread multi-simbol untuk analisis friksi
│   ├── CheckExnessSpecs.mq5                # Cek spesifikasi kontrak/simbol MT5
│   ├── ExportRatesEA.mq5                   # Eksportir candle M1 ke CSV
│   └── presets/                            # Seluruh file preset .set teruji (HF, NT, LiveEA, P70, KAFX)
│
├── src/                                    # Mesin Python Paper Trading & Scanner
│   ├── config.py                           # Profil broker, spek instrumen, & path MT5 lintas OS
│   ├── polan_core.py                       # Engine logika Pola N (Fraktal anti-repaint, 35/65, OCO)
│   ├── virtual_portfolio.py                # Simulasi portofolio, OCO order manager, & Expired Rule
│   ├── dynamic_friction.py                 # Model spread & slippage dinamis berbasis ping + volatilitas
│   ├── mt5_bridge.py                       # Pembaca feed CSV dari PolaN_DataBridge.mq5
│   ├── paper_engine_live.py                # Runner forward-test realtime & ANSI terminal dashboard
│   ├── master_full_replay_m1.py            # Simulasi replay M1 multi-aset dari Yahoo Finance
│   ├── analyze_the5ers_spreads.py          # Pemeringkat instrumen berdasarkan Scalping Friction Index
│   └── telegram_scanner_live.py            # Scanner M1/M5 dengan alert 2 tahap ke Telegram (pakai .env)
│
├── research/                               # Script riset backtest Python & orkestrator tester MT5
│   ├── paths.py                            # Resolver path portabel (env / Repo data / MT5 Wine/Windows)
│   ├── discover_70wr.py                    # Mesin riset fitur & penemuan filter Pro70
│   ├── research_m1_70wr.py                 # Riset preset High-Frequency M1 70%+ WR
│   ├── research_no_trail.py                # Riset varian No-Trail (Fixed TP + BE Lock)
│   ├── research_rr1_1.py                   # Evaluasi preset RR >= 1:1
│   ├── research_math_patterns.py           # Eksplorasi pattern & matematika exit
│   └── run_mt5_*.py                        # Generator .set/.ini & parser report Strategy Tester
│
├── docs/                                   # Dokumentasi & referensi resmi
│   ├── Blueprint_Pola_N_Baku_Expired_Rule.pdf
│   ├── Audit_Forensik_Pola_N_Baku_2003_2026.pdf
│   ├── PRESETS_GUIDE.md                    # Ringkasan parameter Blueprint vs Pro70 & hasil MT5
│   └── MIGRATION_OS.md                     # Checklist backup & setup ulang saat pindah distro/OS
│
├── reports/                                # Grafik PNG hasil Strategy Tester MT5 (HTML berat di-gitignore)
├── video/                                  # Source code Remotion motion graphics (2 menit)
└── data/                                   # Log trade CSV (dataset .jsonl >100MB disimpan terpisah)
```

---

## Ringkasan Strategi

1. **Pola N Baku (Blueprint SOP):**
   - Menentukan **Atap (`hb`)** dan **Lantai (`lc`)** dari swing fraktal terkonfirmasi (anti-repaint).
   - Validasi rentang kotak (`MinSpan <= Span <= MaxSpan`).
   - **Zone Routing:** dekat Atap (`>65%`) -> Single `Buy Stop`; dekat Lantai (`<35%`) -> Single `Sell Stop`; zona Tengah (`35%-65%`) -> **Straddle OCO** (`Buy Stop` & `Sell Stop` sekaligus).
   - **Expired Rule:** Pending order batal otomatis jika melewati batas `15` bar atau terbentuk struktur swing baru sebelum order tersentuh.

2. **KAFX Pola N Pro70 (Data-Engineered Edition):**
   - Menambahkan **Trend Filter M15+H1 EMA(20/50)** (`TrendFilter=4`), **Peak Hours Filter** (`13:00-20:00 UTC`), **BE Lock** berbasis `R` (mis. lock `+0.12R` saat floating `+0.40R`), serta opsi **Trailing** atau **No-Trail**.
   - Ringkasan lengkap angka uji MT5 dan parameter tiap preset tersedia di [docs/PRESETS_GUIDE.md](docs/PRESETS_GUIDE.md).

---

## Quick Start

### 1. Python Paper Engine & Scanner
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Demo offline (tanpa harus membuka MT5)
python3 src/paper_engine_live.py --symbol XAUUSD --profile vt_markets_cent --demo

# Forward-test realtime tersambung ke MT5 (butuh PolaN_DataBridge aktif)
python3 src/paper_engine_live.py --symbol XAUUSD --profile vt_markets_cent

# Telegram Scanner (isi TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID di .env terlebih dahulu)
python3 src/telegram_scanner_live.py
```

### 2. TradingView Pine Script
Gunakan [indicators/tradingview/kafx_pola_n_pro70_v7.pine](indicators/tradingview/kafx_pola_n_pro70_v7.pine) (tampilan minimalis + Brutalist HUD) atau [indicators/tradingview/kafx_pola_n_blueprint_v6.pine](indicators/tradingview/kafx_pola_n_blueprint_v6.pine) (cockpit lengkap) -> paste di **Pine Editor** -> **Add to chart**.

### 3. Pindah Distro Linux / OS Baru
Ikuti panduan lengkap termasuk daftar file besar di luar Git (`data/`, backup MT5, `.env`) di [docs/MIGRATION_OS.md](docs/MIGRATION_OS.md).

---

> **Disclaimer:** Seluruh script, EA, dan hasil pengujian historis di repository ini bertujuan untuk riset kuantitatif dan edukasi. Kinerja masa lalu tidak menjamin hasil di masa depan.
