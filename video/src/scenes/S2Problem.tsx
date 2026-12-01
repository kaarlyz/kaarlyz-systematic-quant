import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedStatNumber, SceneHeader, StaggerCard, TerminalBackdrop } from "../components/MotionPrimitives";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

// S2 — Masalah & Matematika Edge (615 frames = 20.5s)
export const S2Problem: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const DOT_COUNT = 52;
  const seed = (n: number) => ((n * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  const dots = Array.from({ length: DOT_COUNT }, (_, i) => ({
    x: seed(i * 7) * 680 + 30,
    y: seed(i * 11 + 3) * 190 + 25,
    isWin: i < DOT_COUNT * 0.73,
  }));

  const dotsReveal = interpolate(frame, [2.6 * fps, 5.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const trendLineProgress = interpolate(frame, [5.4 * fps, 7.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const barWrapOp = interpolate(frame, [8.0 * fps, 8.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Animated WR needle along Breakeven -> Pro70 edge bar (0%..100%)
  const wrFill = interpolate(frame, [9.2 * fps, 13.5 * fps], [40.9, 73.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const edgeTagOp = interpolate(frame, [13.2 * fps, 14.5 * fps], [0, 1], {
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
          flexDirection: "column",
          padding: "58px 88px 92px 88px",
        }}
      >
        <SceneHeader
          chapter="01"
          kicker="MASALAH & MATEMATIKA"
          title="Mengapa Breakout Biasa Gagal Mencapai 70% WR"
          accent={THEME.coral}
        />

        {/* Top 3 cards */}
        <div style={{ display: "flex", gap: 24, marginBottom: 26 }}>
          <StaggerCard delaySec={0.5} accent={THEME.coral} style={{ flex: 1, padding: "22px 26px" }}>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
                color: THEME.coral,
                letterSpacing: 1.8,
                marginBottom: 8,
              }}
            >
              PASAR TANPA EDGE
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 54,
                fontWeight: 700,
                color: THEME.coral,
                lineHeight: 1.05,
                marginBottom: 8,
              }}
            >
              <AnimatedStatNumber
                startFrame={Math.round(0.8 * fps)}
                durationSec={1.2}
                from={50.0}
                to={40.9}
                decimals={1}
                suffix="% WR"
              />
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 18, color: THEME.textSecondary, lineHeight: 1.45 }}>
              M1 breakout tanpa filter arah &amp; sesi gampang kena false-break → PF di bawah 1.0 saat spread naik.
            </div>
          </StaggerCard>

          <StaggerCard delaySec={1.0} accent={THEME.gold} style={{ flex: 1, padding: "22px 26px" }}>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
                color: THEME.gold,
                letterSpacing: 1.8,
                marginBottom: 8,
              }}
            >
              EKSPERIMEN RR 1:1
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 54,
                fontWeight: 700,
                color: THEME.gold,
                lineHeight: 1.05,
                marginBottom: 8,
              }}
            >
              Limit Matematis
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 18, color: THEME.textSecondary, lineHeight: 1.45 }}>
              Riset engineering Pattern &amp; Math: pada realized RR ≥ 1:1, sangat jarang tembus 70% WR konsisten di OOS.
            </div>
          </StaggerCard>

          <StaggerCard delaySec={1.5} accent={THEME.emerald} style={{ flex: 1, padding: "22px 26px" }}>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
                color: THEME.emerald,
                letterSpacing: 1.8,
                marginBottom: 8,
              }}
            >
              SOLUSI ASIMETRIS PRO70
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 54,
                fontWeight: 700,
                color: THEME.emerald,
                lineHeight: 1.05,
                marginBottom: 8,
              }}
            >
              BE{" "}
              <AnimatedStatNumber
                startFrame={Math.round(2.0 * fps)}
                durationSec={1.2}
                from={50.0}
                to={67.5}
                decimals={1}
                suffix="%"
              />
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 18, color: THEME.textSecondary, lineHeight: 1.45 }}>
              Di realized RR 1:0.48, breakeven ada di 67.5% WR. Pola N Pro70 mencapai 73.0%–75.6% → EV positif kuat.
            </div>
          </StaggerCard>
        </div>

        {/* Middle: Random scatter vs Structured Pola N */}
        <div style={{ display: "flex", gap: 26, marginBottom: 24, flex: 1 }}>
          <div
            style={{
              flex: 1,
              backgroundColor: THEME.bgCard,
              border: `1px solid ${THEME.border}`,
              borderRadius: 18,
              padding: "18px 24px",
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
                color: THEME.coral,
                letterSpacing: 1.4,
                marginBottom: 10,
              }}
            >
              <span>◦ BASELINE M1 TANPA FILTER</span>
              <span>WR 40.9% • NOISY</span>
            </div>
            <svg width="100%" viewBox="0 0 740 240" style={{ flex: 1 }}>
              <line x1={20} y1={120} x2={720} y2={120} stroke="rgba(255,255,255,0.14)" strokeWidth={1.5} />
              {dots.map((dot, i) => (
                <circle
                  key={i}
                  cx={dot.x}
                  cy={dot.y}
                  r={6}
                  fill={i % 2 === 0 ? THEME.coral : "rgba(148,163,184,0.45)"}
                  opacity={interpolate(
                    frame,
                    [2.6 * fps + i * 1.4, 2.6 * fps + i * 1.4 + 14],
                    [0, dotsReveal * 0.85],
                    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                  )}
                />
              ))}
              <line
                x1={25}
                y1={115}
                x2={25 + 690 * trendLineProgress}
                y2={115 + 32 * trendLineProgress}
                stroke={THEME.coral}
                strokeWidth={2.5}
                strokeDasharray="7 5"
              />
            </svg>
          </div>

          <div
            style={{
              flex: 1,
              backgroundColor: THEME.bgCard,
              border: `1px solid rgba(0, 245, 168, 0.35)`,
              borderRadius: 18,
              padding: "18px 24px",
              display: "flex",
              flexDirection: "column",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontFamily: FONT_MONO,
                fontSize: 15,
                fontWeight: 700,
                color: THEME.emerald,
                letterSpacing: 1.4,
                marginBottom: 10,
              }}
            >
              <span>● POLA N PRO70 (TF4 + BE LOCK)</span>
              <span>WR 73.0% • PF 1.33</span>
            </div>
            <svg width="100%" viewBox="0 0 740 240" style={{ flex: 1 }}>
              <line x1={20} y1={205} x2={720} y2={205} stroke="rgba(255,255,255,0.14)" strokeWidth={1.5} />
              {dots.map((dot, i) => {
                const sx = (i / DOT_COUNT) * 680 + 30;
                const sy = 205 - (i / DOT_COUNT) * 165 + (seed(i * 13 + 7) - 0.5) * 30;
                return (
                  <circle
                    key={i}
                    cx={sx}
                    cy={sy}
                    r={6.5}
                    fill={dot.isWin ? THEME.emerald : THEME.coral}
                    opacity={interpolate(
                      frame,
                      [3.3 * fps + i * 1.4, 3.3 * fps + i * 1.4 + 14],
                      [0, dotsReveal * 0.95],
                      { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                    )}
                  />
                );
              })}
              <line
                x1={30}
                y1={205}
                x2={30 + 680 * trendLineProgress}
                y2={205 - 165 * trendLineProgress}
                stroke={THEME.emerald}
                strokeWidth={3}
              />
            </svg>
          </div>
        </div>

        {/* Bottom: Breakeven Formula Spectrum (fills 8s -> 20s) */}
        <div
          style={{
            opacity: barWrapOp,
            backgroundColor: THEME.bgCard,
            border: `1px solid ${THEME.borderBright}`,
            borderRadius: 18,
            padding: "20px 30px",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 12,
            }}
          >
            <span style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 700, color: THEME.cyan }}>
              FORMULA BREAKEVEN: BE WR = 1 / (1 + RR) = 67.5% @ RR 1:0.48
            </span>
            <span
              style={{
                fontFamily: FONT_MONO,
                fontSize: 18,
                fontWeight: 700,
                color: wrFill >= 67.5 ? THEME.emerald : THEME.gold,
                opacity: edgeTagOp,
              }}
            >
              NET EDGE: +5.5% s/d +8.1% DI ATAS BREAKEVEN ✓
            </span>
          </div>

          <div
            style={{
              position: "relative",
              height: 28,
              borderRadius: 14,
              backgroundColor: "rgba(255,255,255,0.08)",
              overflow: "hidden",
            }}
          >
            {/* Active WR fill */}
            <div
              style={{
                height: "100%",
                width: `${wrFill}%`,
                borderRadius: 14,
                background: `linear-gradient(90deg, ${THEME.coral} 0%, ${THEME.gold} 58%, ${THEME.emerald} 82%)`,
              }}
            />
            {/* BE Marker 67.5% */}
            <div
              style={{
                position: "absolute",
                left: "67.5%",
                top: 0,
                bottom: 0,
                width: 3,
                backgroundColor: "#FFFFFF",
              }}
            />
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              fontFamily: FONT_MONO,
              fontSize: 15,
              color: THEME.textSecondary,
              marginTop: 8,
            }}
          >
            <span>0%</span>
            <span style={{ color: THEME.coral }}>M1 Base: 40.9%</span>
            <span style={{ color: THEME.text, fontWeight: 700 }}>BE Threshold: 67.5% ▲</span>
            <span style={{ color: THEME.emerald, fontWeight: 700 }}>Pro70: 73.0% – 75.6% ★</span>
            <span>100%</span>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
