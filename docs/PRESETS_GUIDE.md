# Panduan Preset & Parameter Strategi (Blueprint vs Pro70)

Dokumen ini merangkum parameter inti strategi **KAFX Pola N** berdasarkan SOP Blueprint PDF, implementasi Pine Script, serta file `.mq5` dan `.set` yang sudah diuji di MetaTrader 5 Strategy Tester.

---

## 1. Aturan Inti Pola N Baku (Blueprint SOP)

Referensi lengkap ada di [Blueprint_Pola_N_Baku_Expired_Rule.pdf](Blueprint_Pola_N_Baku_Expired_Rule.pdf) dan [Audit_Forensik_Pola_N_Baku_2003_2026.pdf](Audit_Forensik_Pola_N_Baku_2003_2026.pdf).

1. **Deteksi Kotak Fraktal (Anti-Repaint):**
   - `Atap (hb)` = Swing High terkonfirmasi dengan lookback `k` bar di kiri & kanan.
   - `Lantai (lc)` = Swing Low terkonfirmasi dengan lookback `k` bar di kiri & kanan.
   - `Span = hb - lc` harus berada dalam rentang `MinSpan <= Span <= MaxSpan`.
2. **Zone Routing (Posisi Harga di Dalam Kotak):**
   - `> 65%` (dekat Atap) -> **Single Buy Stop** di Atap (`hb`), SL di bawah Lantai (`lc - buffer`).
   - `< 35%` (dekat Lantai) -> **Single Sell Stop** di Lantai (`lc`), SL di atas Atap (`hb + buffer`).
   - `35% - 65%` (Tengah) -> **Straddle OCO** (Buy Stop di Atap + Sell Stop di Lantai; salah satu terisi, lawannya dibatalkan).
3. **Expired Rule (Anti-Whipsaw):**
   - Pending order dibatalkan jika melebihi batas bar (`ExpiryBars`, standar `15` bar) **atau** muncul swing baru (`CancelNewSwing`).
4. **Filter Jam Rollover:**
   - Blokir jam pergantian hari/spread melebar (`21:00–23:00 UTC` / `04:00–06:00 WIB`).

---

## 2. Perbandingan Indikator TradingView (`indicators/tradingview/`)

| File | Versi | RR Default | Kegunaan |
|---|---|---|---|
| `kafx_pola_n_pro70_v7.pine` | **v7 Clean (Terbaru)** | `1.2` (`1:1.2`) | Chart bersih (marker `plotshape`), histori dibatasi (`show_history`), HUD Brutalist di tengah (`middle_center`), toggle `EMA Trend Filter (M15+H1)` & `Peak Hours (13-20 UTC)`. |
| `kafx_pola_n_blueprint_v6.pine` | v6.2 Live Cockpit | `1.5` (`1:1.5`) | Dashboard cockpit 9 baris kanan atas, auto-detect multi-aset (`XAUUSD`, `NAS100`, `EURUSD`, `GBPUSD`, `GBPJPY`, Crypto), calon kotak live preview. |
| `kafx_pola_n_v6.pine` | v6.0 Awal | `1.5` (`1:1.5`) | Versi awal breakout N dasar dengan garis kaki N dan filter sesi London/Late NY (belum ada straddle 35/65 & expired rule). |

> **Catatan RR:** Di seluruh script Pine Script dan MQL5, angka `1.2` berarti rasio **1 : 1.2** (`TP = Entry + 1.2 * Jarak_SL`), sedangkan `1.5` berarti **1 : 1.5** sesuai SOP Blueprint Baku.

---

## 3. Preset Expert Advisor MT5 Teruji (`experts/presets/`)

Seluruh ringkasan di bawah diambil langsung dari laporan MT5 Strategy Tester (`reports/TesterReport_*.htm`) dan file `.set` di `experts/presets/`.

| Preset / `.set` | EA | Simbol & TF | Swing `k` / Span / Exp | Risk & Exit (`TargetRR`, `BE`, `Trail`) | Filter | Hasil Tercatat (`TesterReport_*.htm`) |
|---|---|---|---|---|---|---|
| `P70_U_Base24.set` | `KAFX_PolaN_Pro70_Test` | `USTECc` | `k=3`, Span `25–80`, `Exp=15`, CancelNewSwing=`true` | `RR=1.5`, `BE_Trail=false` | All 24h (Rollover blocked) | `769` trades, WR `45.64%`, PF `1.28`, Max DD `0.02%` |
| `HF_U_M1_Peak1320_TF4_Max2.set` | `KAFX_PolaN_Pro70_Test` | `USTECc` `M1` | `k=5`, Span `15–70`, `Exp=30`, CancelNewSwing=`false` | `RR=1.2`, `BE@0.40R -> +0.12R`, `TrailDist=0.20R`, MaxPos=`2` | `TrendFilter=4` (M15+H1 EMA), Peak `13–20 UTC` | `1932` trades, WR `73.55%`, PF `1.33`, Max DD `0.02%` |
| `LiveEA_U_M1_K12_PreNY.set` | `KAFX_PolaN_UangJajan_EA` | `USTECc` `M1` | `k=12`, Span `25–80`, `Exp=45`, CancelNewSwing=`false` | `RR=1.2`, `BE@0.40R -> +0.08R`, `TrailDist=0.20R`, SingleTrade | Jam `11–14 UTC` | `1388` trades, WR `71.83%`, PF `1.23`, Max DD `0.02%` |
| `LiveEA_U_Trail_PreNY.set` | `KAFX_PolaN_UangJajan_EA` | `USTECc` | `k=3`, Span `25–80`, `Exp=15`, CancelNewSwing=`true` | `RR=1.2`, `BE@0.50R -> +0.10R`, `TrailDist=0.25R`, SingleTrade | Jam `11–14 UTC` | `353` trades, WR `72.52%`, PF `1.54`, Max DD `0.01%` |
| `NT_U_M1_Peak_TF4_BE40_L20_TP08.set` | `KAFX_PolaN_Pro70_Test` | `USTECc` `M1` | `k=5`, Span `15–70`, `Exp=30`, CancelNewSwing=`false` | `RR=0.80`, `BE@0.40R -> +0.20R`, **No Trail (`TrailDist=0`)**, MaxPos=`2` | `TrendFilter=4`, Peak `13–20 UTC` | `1902` trades, WR `73.40%`, PF `1.23`, Max DD `0.03%` |
| `NT_U_M15_All24_BE40_L20_TP08.set` | `KAFX_PolaN_Pro70_Test` | `USTECc` `M15` | `k=3`, Span `25–80`, `Exp=15`, CancelNewSwing=`true` | `RR=0.80`, `BE@0.40R -> +0.20R`, **No Trail (`TrailDist=0`)**, SingleTrade | All 24h (`BlockRollover=true`) | `1096` trades, WR `76.09%`, PF `1.37`, Max DD `0.01%` |
| `NT_X_M30_PreNY_BE45_TP10.set` | `KAFX_PolaN_Pro70_Test` | `XAUUSDc` `M30` | `k=3`, Span `8–50`, `Exp=15`, CancelNewSwing=`true` | `RR=1.00`, `BE@0.45R -> +0.12R`, **No Trail (`TrailDist=0`)**, SingleTrade | `TrendFilter=2` (H1 EMA), `11–14 UTC` | `244` trades, WR `73.36%`, PF `1.36`, Max DD `0.52%` |

---

## 4. Daftar File EA di `experts/`

- `KAFX_PolaN_UangJajan_EA.mq5` — EA utama multi-fitur dengan HUD on-chart, mode IDR lock/trail maupun Blueprint R-based BE/trail.
- `KAFX_PolaN_Pro70_Test.mq5` — EA riset/eksekusi Pro70 (mendukung `TrendFilter` 0–4, `M1CloseConfirm`, `SLBufferExtra`, `BETriggerR`/`BELockR`/`TrailDistR`, `MaxOpenPositions`).
- `PolaN_Baku_EA.mq5` — EA SOP Blueprint Baku murni (RR 1:1.5, Straddle OCO, Expired Rule, guard loss harian).
- `PolaN_PropFirm_Guardian.mq5` — EA khusus prop firm (hard risk cap USD, daily loss circuit breaker, single position lock).
- `PolaN_DataBridge.mq5` — Jembatan CSV realtime MT5 (`polan_bridge.csv`, `polan_tick.csv`, `polan_account.csv`) untuk `src/paper_engine_live.py`.
- `The5ers_SpreadMonitor.mq5` — Pemindai spread multi-simbol ke `the5ers_all_spreads.csv` untuk `src/analyze_the5ers_spreads.py`.
- `CheckExnessSpecs.mq5` & `ExportRatesEA.mq5` — Utilitas cek spesifikasi simbol & ekspor bar M1 CSV.
