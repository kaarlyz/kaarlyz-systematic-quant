import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { SceneHeader, TerminalBackdrop } from "../components/MotionPrimitives";
import { HOURLY_USTEC_M1 } from "../data/metrics";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

// S3 — Metode Pola N + Hourly Edge Scanner (690 frames = 23.0s)
export const S3Method: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const switchFrame = 11.5 * fps;
  const diagramOp = interpolate(frame, [switchFrame - 12, switchFrame + 6], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const hourlyOp = interpolate(frame, [switchFrame - 6, switchFrame + 14], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Diagram animations (Stage A: 0s -> 11.5s)
  const boxReveal = interpolate(frame, [1.0 * fps, 1.9 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const candleReveal = interpolate(frame, [2.0 * fps, 3.6 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const arrowReveal = interpolate(frame, [3.8 * fps, 4.9 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const beTriggerOp = interpolate(frame, [5.4 * fps, 6.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const tpRevealOp = interpolate(frame, [6.6 * fps, 7.5 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Stage A coordinates inside 740x540 viewBox — clean generous vertical spacing for callouts
  const SVG_W = 740;
  const SVG_H = 540;
  const BASE_Y = 485;
  const TOP_Y = 48;
  const RANGE = BASE_Y - TOP_Y;
  // Price bounds: 60..146 so TP (136), BE Lock (122), Entry (111), Atap (104), Lantai (68) never collide!
  const priceToY = (p: number) => BASE_Y - ((p - 60) / 86) * RANGE;

  const CWIDTH = 52;
  const candles = [
    { x: 56, o: 90, h: 104, l: 82, c: 98, bull: true },
    { x: 132, o: 98, h: 101, l: 75, c: 80, bull: false },
    { x: 208, o: 80, h: 88, l: 68, c: 72, bull: false },
    { x: 284, o: 72, h: 96, l: 70, c: 94, bull: true },
    { x: 360, o: 94, h: 126, l: 92, c: 120, bull: true },
  ];

  const swingHigh = 104;
  const swingLow = 68;
  const entryLevel = 110;
  const beLockLevel = 122;
  const tpLevel = 136;

  const steps = [
    {
      num: "01",
      color: THEME.cyan,
      title: "Deteksi Kotak Swing K=5",
      desc: "5 bar membentuk Atap & Lantai swing. Span dikalibrasi 15–70 USD + entry buffer +2.0.",
      highlightEndSec: 5.5,
    },
    {
      num: "02",
      color: THEME.emerald,
      title: "Trend Filter TF4 (M15 + H1 EMA 20/50)",
      desc: "Buy Stop / Sell Stop hanya valid bila harga & EMA(20/50) di M15 dan H1 sejajar.",
      highlightEndSec: 11.5,
    },
    {
      num: "03",
      color: THEME.gold,
      title: "BE Lock (Trigger 0.40R → Lock +0.08R)",
      desc: "Begitu profit +0.40R tersentuh, SL bergeser mengunci profit → anti balik rugi.",
      highlightEndSec: 17.0,
    },
    {
      num: "04",
      color: THEME.coral,
      title: "2 Mode Exit & Filter Peak 13:00–20:00 UTC",
      desc: "HF Trail 0.20R (3.92/hari) atau No-Trail set-and-forget. Fokus jam likuiditas puncak.",
      highlightEndSec: 23.0,
    },
  ];

  const filterReveal = interpolate(frame, [4.2 * fps, 5.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill>
      <TerminalBackdrop />

      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "row",
          padding: "56px 76px 92px 88px",
          gap: 50,
        }}
      >
        {/* Left: Method Steps */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
          <div>
            <SceneHeader
              chapter="02"
              kicker="ARSITEKTUR & SESSION EDGE"
              title="Pola N Swing Box & Filter Jam"
              accent={THEME.cyan}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              {steps.map((step, i) => {
                const start = (0.7 + i * 0.55) * fps;
                const op = interpolate(frame, [start, start + 0.4 * fps], [0, 1], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                });
                const tx = interpolate(frame, [start, start + 0.5 * fps], [-24, 0], {
                  extrapolateLeft: "clamp",
                  extrapolateRight: "clamp",
                  easing: Easing.bezier(0.16, 1, 0.3, 1),
                });
                const prevEnd = i === 0 ? 0 : steps[i - 1].highlightEndSec;
                const isFocused = frame >= prevEnd * fps && frame < step.highlightEndSec * fps;

                return (
                  <div
                    key={step.num}
                    style={{
                      display: "flex",
                      gap: 18,
                      padding: "18px 22px",
                      borderRadius: 14,
                      backgroundColor: isFocused ? "rgba(56, 189, 248, 0.09)" : THEME.bgCard,
                      border: `1px solid ${isFocused ? step.color : THEME.border}`,
                      opacity: op,
                      translate: `${tx}px 0px`,
                    }}
                  >
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 20,
                        fontWeight: 700,
                        color: step.color,
                        minWidth: 34,
                      }}
                    >
                      {step.num}
                    </div>
                    <div>
                      <div
                        style={{
                          fontFamily: FONT_MONO,
                          fontSize: 19,
                          fontWeight: 700,
                          color: step.color,
                          marginBottom: 5,
                        }}
                      >
                        {step.title}
                      </div>
                      <div
                        style={{
                          fontFamily: FONT_BODY,
                          fontSize: 17,
                          color: THEME.textSecondary,
                          lineHeight: 1.48,
                        }}
                      >
                        {step.desc}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div
            style={{
              display: "flex",
              flexDirection: "column",
              gap: 14,
              opacity: filterReveal,
            }}
          >
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              {["M15 EMA(20/50)", "H1 EMA(20/50)", "Max 2 Open Pos", "Peak 13–20 UTC", "Anti-Rollover"].map((b) => (
                <span
                  key={b}
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 14,
                    fontWeight: 700,
                    color: THEME.cyan,
                    backgroundColor: THEME.cyanDim,
                    border: `1px solid ${THEME.borderBright}`,
                    borderRadius: 8,
                    padding: "6px 14px",
                  }}
                >
                  {b}
                </span>
              ))}
            </div>
            <div
              style={{
                backgroundColor: THEME.bgCard,
                border: `1px solid ${THEME.border}`,
                borderRadius: 12,
                padding: "12px 18px",
                fontFamily: FONT_MONO,
                fontSize: 14,
                color: THEME.textSecondary,
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>MODE TRAIL: TP 1.2R / Trail 0.20R</span>
              <span style={{ color: THEME.gold }}>NO-TRAIL: BE 0.45→0.12R TP 1.0R</span>
            </div>
          </div>
        </div>

        {/* Right: Dual-Stage Visualizer Panel */}
        <div
          style={{
            width: 820,
            backgroundColor: THEME.bgCard,
            border: `1px solid ${THEME.borderBright}`,
            borderRadius: 22,
            padding: "24px 28px",
            position: "relative",
            overflow: "hidden",
            display: "flex",
            flexDirection: "column",
            boxShadow: "0 24px 60px rgba(0, 0, 0, 0.5)",
          }}
        >
          {/* Stage Indicator Pills */}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <div style={{ display: "flex", gap: 10 }}>
              <span
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 14,
                  fontWeight: 700,
                  padding: "5px 14px",
                  borderRadius: 8,
                  color: diagramOp > 0.5 ? THEME.bg : THEME.textSecondary,
                  backgroundColor: diagramOp > 0.5 ? THEME.cyan : "rgba(255,255,255,0.06)",
                }}
              >
                01 • SWING BOX DIAGRAM
              </span>
              <span
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 14,
                  fontWeight: 700,
                  padding: "5px 14px",
                  borderRadius: 8,
                  color: hourlyOp > 0.5 ? THEME.bg : THEME.textSecondary,
                  backgroundColor: hourlyOp > 0.5 ? THEME.emerald : "rgba(255,255,255,0.06)",
                }}
              >
                02 • 22-HOUR EDGE SCANNER
              </span>
            </div>
            <span style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.textMuted }}>USTECc M1 REAL DATA</span>
          </div>

          {/* Stage A: Pola N Candlestick Breakout Diagram */}
          <div
            style={{
              position: "absolute",
              top: 72,
              left: 28,
              right: 28,
              bottom: 24,
              opacity: diagramOp,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
            }}
          >
            <svg width="100%" viewBox={`0 0 ${SVG_W} ${SVG_H}`}>
              <defs>
                <marker id="arrowGreen" markerWidth="9" markerHeight="9" refX="5" refY="4.5" orient="auto">
                  <polygon points="0,0 9,4.5 0,9" fill={THEME.emerald} />
                </marker>
              </defs>

              {/* Swing Box */}
              <rect
                x={42}
                y={priceToY(swingHigh)}
                width={308}
                height={priceToY(swingLow) - priceToY(swingHigh)}
                fill="rgba(56, 189, 248, 0.06)"
                stroke={THEME.cyan}
                strokeWidth={2}
                strokeDasharray="8 5"
                rx={6}
                opacity={boxReveal}
              />
              <text x={48} y={priceToY(swingHigh) - 12} fill={THEME.cyan} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={boxReveal}>
                ← K=5 SWING BOX (SPAN 15–70) →
              </text>

              {/* Horizontal guidelines & separated right-side callouts */}
              {/* 1. LANTAI / SL */}
              <line x1={42} y1={priceToY(swingLow)} x2={470} y2={priceToY(swingLow)} stroke={THEME.coral} strokeWidth={1.8} strokeDasharray="5 4" opacity={boxReveal} />
              <rect x={478} y={priceToY(swingLow) - 17} width={236} height={34} rx={7} fill={THEME.coralDim} stroke={THEME.coral} opacity={boxReveal} />
              <text x={492} y={priceToY(swingLow) + 5} fill={THEME.coral} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={boxReveal}>
                LANTAI / SL AWAL
              </text>

              {/* 2. ATAP */}
              <line x1={350} y1={priceToY(swingHigh)} x2={470} y2={priceToY(swingHigh)} stroke={THEME.cyan} strokeWidth={1.8} strokeDasharray="4 4" opacity={boxReveal} />
              <rect x={478} y={priceToY(swingHigh) - 17} width={236} height={34} rx={7} fill={THEME.cyanDim} stroke={THEME.cyan} opacity={boxReveal} />
              <text x={492} y={priceToY(swingHigh) + 5} fill={THEME.cyan} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={boxReveal}>
                ATAP (SWING HIGH)
              </text>

              {/* Candles */}
              {candles.map((c, i) => (
                <g
                  key={i}
                  opacity={interpolate(
                    frame,
                    [2.0 * fps + i * 9, 2.0 * fps + i * 9 + 16],
                    [0, candleReveal],
                    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                  )}
                >
                  <line
                    x1={c.x + CWIDTH / 2}
                    y1={priceToY(c.h)}
                    x2={c.x + CWIDTH / 2}
                    y2={priceToY(c.l)}
                    stroke={c.bull ? THEME.emerald : THEME.coral}
                    strokeWidth={3}
                  />
                  <rect
                    x={c.x}
                    y={Math.min(priceToY(c.o), priceToY(c.c))}
                    width={CWIDTH}
                    height={Math.max(6, Math.abs(priceToY(c.o) - priceToY(c.c)))}
                    fill={c.bull ? THEME.emerald : THEME.coral}
                    rx={4}
                  />
                </g>
              ))}

              {/* 3. ENTRY (+2.0 Buf) */}
              <line x1={356} y1={priceToY(entryLevel)} x2={470} y2={priceToY(entryLevel)} stroke={THEME.text} strokeWidth={1.8} opacity={arrowReveal} />
              <rect x={478} y={priceToY(entryLevel) - 17} width={236} height={34} rx={7} fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.4)" opacity={arrowReveal} />
              <text x={492} y={priceToY(entryLevel) + 5} fill={THEME.text} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={arrowReveal}>
                ENTRY (+2.0 BUF)
              </text>

              {/* 4. BE LOCK */}
              <line x1={356} y1={priceToY(beLockLevel)} x2={470} y2={priceToY(beLockLevel)} stroke={THEME.gold} strokeWidth={2.2} strokeDasharray="6 4" opacity={beTriggerOp} />
              <rect x={478} y={priceToY(beLockLevel) - 17} width={236} height={34} rx={7} fill={THEME.goldDim} stroke={THEME.gold} opacity={beTriggerOp} />
              <text x={492} y={priceToY(beLockLevel) + 5} fill={THEME.gold} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={beTriggerOp}>
                BE LOCK +0.08R 🔒
              </text>

              {/* 5. TP TARGET */}
              <line x1={356} y1={priceToY(tpLevel)} x2={470} y2={priceToY(tpLevel)} stroke={THEME.emerald} strokeWidth={2.4} strokeDasharray="6 4" opacity={tpRevealOp} />
              <rect x={478} y={priceToY(tpLevel) - 17} width={236} height={34} rx={7} fill={THEME.emeraldDim} stroke={THEME.emerald} opacity={tpRevealOp} />
              <text x={492} y={priceToY(tpLevel) + 5} fill={THEME.emerald} fontFamily={FONT_MONO} fontSize={15} fontWeight={700} opacity={tpRevealOp}>
                TP / TRAIL EXIT ✓
              </text>

              {/* Breakout Trajectory Arrow */}
              <line
                x1={candles[4].x + CWIDTH / 2}
                y1={priceToY(entryLevel) + 12}
                x2={candles[4].x + CWIDTH / 2}
                y2={priceToY(tpLevel) + 6}
                stroke={THEME.emerald}
                strokeWidth={4}
                markerEnd="url(#arrowGreen)"
                opacity={arrowReveal}
              />
            </svg>
          </div>

          {/* Stage B: 22-Hour Session Edge Chart (from HOURLY_USTEC_M1) */}
          <div
            style={{
              position: "absolute",
              top: 72,
              left: 28,
              right: 28,
              bottom: 24,
              opacity: hourlyOp,
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 28, fontWeight: 700, color: THEME.text }}>
                  Profit Factor &amp; WR per Jam UTC
                </div>
                <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
                  Filter Peak 13:00–20:00 UTC (Puncak Jam 18 UTC: PF 1.44 • WR 76.3%)
                </div>
              </div>
              <span
                style={{
                  fontFamily: FONT_MONO,
                  fontSize: 14,
                  fontWeight: 700,
                  color: THEME.emerald,
                  backgroundColor: THEME.emeraldDim,
                  border: `1px solid ${THEME.emerald}`,
                  borderRadius: 8,
                  padding: "6px 14px",
                  whiteSpace: "nowrap",
                }}
              >
                PEAK WINDOW 13–20 UTC
              </span>
            </div>

            <svg width="100%" viewBox="0 0 740 370" style={{ flex: 1 }}>
              {/* PF = 1.00 baseline */}
              <line x1={40} y1={225} x2={722} y2={225} stroke="rgba(255,255,255,0.28)" strokeWidth={1.5} strokeDasharray="6 4" />
              <text x={32} y={230} textAnchor="end" fill={THEME.textSecondary} fontFamily={FONT_MONO} fontSize={14} fontWeight={600}>
                1.0
              </text>

              {/* Peak window highlight zone covering indices 13..20 (13:00–20:00 UTC inclusive = 8 bars) */}
              <rect
                x={44 + 13 * 30.2}
                y={16}
                width={8 * 30.2}
                height={314}
                fill="rgba(0, 245, 168, 0.08)"
                stroke="rgba(0, 245, 168, 0.4)"
                strokeDasharray="5 4"
                rx={6}
              />

              {HOURLY_USTEC_M1.map((row, idx) => {
                const barGrow = interpolate(
                  frame,
                  [switchFrame + 6 + idx * 3, switchFrame + 24 + idx * 3],
                  [0, 1],
                  { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) }
                );
                // Baseline y=225 for PF=1.0; scale 1.0..1.5 upward to y=45 and <1.0 down smoothly
                const normH = Math.max(14, ((row.pf - 0.65) / 0.85) * 265) * barGrow;
                const x = 49 + idx * 30.2;
                const y = 315 - normH;
                const hrNum = Number(row.hr);
                const inPeak1320 = hrNum >= 13 && hrNum <= 20;
                const isBest = row.hr === "18";
                const isWinPf = row.pf >= 1.0;
                const color = isBest
                  ? THEME.gold
                  : inPeak1320 && isWinPf
                    ? THEME.emerald
                    : isWinPf
                      ? THEME.cyan
                      : THEME.coral;

                return (
                  <g key={row.hr}>
                    <rect
                      x={x}
                      y={y}
                      width={21}
                      height={normH}
                      rx={4}
                      fill={color}
                      opacity={inPeak1320 || isBest ? 0.96 : 0.48}
                    />
                    <text
                      x={x + 10.5}
                      y={340}
                      textAnchor="middle"
                      fill={inPeak1320 ? THEME.text : THEME.textMuted}
                      fontFamily={FONT_MONO}
                      fontSize={12}
                      fontWeight={inPeak1320 ? 700 : 500}
                    >
                      {row.hr}
                    </text>
                    {isBest && barGrow > 0.85 && (
                      <text x={x + 10.5} y={y - 10} textAnchor="middle" fill={THEME.gold} fontFamily={FONT_MONO} fontSize={14} fontWeight={700}>
                        1.44★
                      </text>
                    )}
                  </g>
                );
              })}
            </svg>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
