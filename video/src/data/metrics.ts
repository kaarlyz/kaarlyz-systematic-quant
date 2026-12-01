// Data asli terverifikasi dari Python M1 Backtest & Exness MT5 Strategy Tester (Model=1 Every Tick)

export const HOURLY_USTEC_M1 = [
  { hr: "00", pf: 0.87, wr: 66.2, peak: false },
  { hr: "01", pf: 0.95, wr: 68.5, peak: false },
  { hr: "02", pf: 0.86, wr: 66.0, peak: false },
  { hr: "03", pf: 1.26, wr: 73.8, peak: false },
  { hr: "04", pf: 1.04, wr: 69.3, peak: false },
  { hr: "05", pf: 0.91, wr: 69.1, peak: false },
  { hr: "06", pf: 1.40, wr: 75.0, peak: false },
  { hr: "07", pf: 0.91, wr: 66.9, peak: false },
  { hr: "08", pf: 1.18, wr: 73.5, peak: false },
  { hr: "09", pf: 0.89, wr: 67.7, peak: false },
  { hr: "10", pf: 1.13, wr: 71.2, peak: false },
  { hr: "11", pf: 1.02, wr: 68.7, peak: true },
  { hr: "12", pf: 0.95, wr: 69.1, peak: true },
  { hr: "13", pf: 1.06, wr: 67.8, peak: true },
  { hr: "14", pf: 1.13, wr: 69.2, peak: true },
  { hr: "15", pf: 1.16, wr: 71.3, peak: true },
  { hr: "16", pf: 0.84, wr: 66.4, peak: true },
  { hr: "17", pf: 1.02, wr: 69.9, peak: true },
  { hr: "18", pf: 1.44, wr: 76.3, peak: true },
  { hr: "19", pf: 0.99, wr: 69.0, peak: true },
  { hr: "20", pf: 1.11, wr: 70.3, peak: true },
  { hr: "23", pf: 1.28, wr: 72.6, peak: false },
];

export const BENCHMARKS = [
  {
    label: "USTECc M15 • LiveEA PreNY",
    tag: "Tanpa ubah kode EA",
    baseWr: 45.6,
    proWr: 72.5,
    oosWr: 73.8,
    pf: "1.54",
    freq: "0.72/hari",
    accent: "#00F5A8",
  },
  {
    label: "USTECc M1 • LiveEA K12",
    tag: "2x Net Profit vs M1 Base",
    baseWr: 40.9,
    proWr: 71.8,
    oosWr: 74.0,
    pf: "1.23",
    freq: "2.82/hari",
    accent: "#38BDF8",
  },
  {
    label: "USTECc M1 • Peak 13-20 Max2",
    tag: "High-Freq M15+H1 EMA",
    baseWr: 40.9,
    proWr: 73.0,
    oosWr: 73.6,
    pf: "1.33",
    freq: "3.92/hari",
    accent: "#00F5A8",
  },
  {
    label: "XAUUSDc M30 • No-Trail",
    tag: "3 Tahun • BE 0.45→0.12 TP 1.0",
    baseWr: 42.0,
    proWr: 73.4,
    oosWr: 75.6,
    pf: "1.36",
    freq: "0.32/hari",
    accent: "#F59E0B",
  },
];

// 60 titik real balance delta (+USD @ 0.10 lot) langsung dari laporan Exness MT5
export const HF_EQUITY_CURVE = [
  0.0, -0.15, 0.01, 0.41, 0.48, 0.53, 0.87, 0.73, 1.43, 1.55,
  1.66, 1.41, 1.28, 1.39, 1.29, 1.6, 1.68, 1.72, 2.0, 2.0,
  2.07, 2.25, 2.28, 2.41, 2.51, 2.44, 2.44, 3.0, 3.24, 3.39,
  3.52, 3.59, 3.8, 3.76, 3.62, 3.87, 3.96, 4.2, 4.46, 4.88,
  5.32, 5.58, 5.47, 5.92, 5.86, 6.33, 6.38, 6.76, 6.83, 6.84,
  7.22, 7.2, 6.88, 6.88, 7.01, 6.97, 7.11, 7.18, 7.42, 7.73,
];

export const BASE_EQUITY_CURVE = [
  0.0, 0.32, -0.09, -0.44, -0.37, -0.04, -0.47, -0.56, -0.21, 0.53,
  0.81, 0.55, 0.96, 0.7, 0.24, 0.06, -0.25, -0.55, -0.35, -0.84,
  -0.7, -1.14, -0.89, -1.31, -1.34, -2.39, -2.51, -1.93, -2.21, -2.34,
  -2.32, -2.39, -2.59, -2.86, -3.05, -3.51, -2.36, -2.03, -1.68, -2.25,
  -2.2, -0.93, -0.17, 0.12, -0.09, 1.18, 1.01, 1.86, 2.46, 2.62,
  2.59, 2.19, 2.74, 2.31, 1.46, 1.6, 1.82, 2.07, 2.35, 2.44,
];
