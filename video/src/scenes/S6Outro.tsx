import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedStatNumber, SceneHeader, StaggerCard, TerminalBackdrop } from "../components/MotionPrimitives";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

// S6 — Summary & Deployment Outro (555 frames = 18.5s)
export const S6Outro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const checklist = [
    {
      num: "01",
      accent: THEME.emerald,
      title: "High-Frequency Scalping (USTECc M1)",
      desc: "Peak 13:00–20:00 UTC • TF4 M15+H1 EMA • Max 2 Pos • 3.92 trade/hari @ 73.0% WR (OOS 73.6%).",
      specs: [
        { k: "WR FULL / OOS", v: "73.0% / 73.6%" },
        { k: "PF / MAX DD", v: "1.33 / $0.64" },
      ],
    },
    {
      num: "02",
      accent: THEME.gold,
      title: "No-Trail Set & Forget (XAUUSDc M30)",
      desc: "Tanpa trailing • BE Trigger 0.45R → Lock +0.12R → TP 1.0R • 3 Tahun Verified @ 73.4% WR (OOS 75.6%).",
      specs: [
        { k: "WR FULL / OOS", v: "73.4% / 75.6%" },
        { k: "PF / MODE", v: "1.36 / No-Trail" },
      ],
    },
    {
      num: "03",
      accent: THEME.cyan,
      title: "Conservative LiveEA (USTECc M15)",
      desc: "Tanpa ubah kode EA • Pre-NY Session • PF tertinggi 1.54 • Max DD cuma 0.01% ($0.27 @ $5,000).",
      specs: [
        { k: "WR FULL / OOS", v: "72.5% / 73.8%" },
        { k: "PF / MAX DD", v: "1.54 / $0.27" },
      ],
    },
  ];

  const brandOp = interpolate(frame, [6.5 * fps, 7.6 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const brandScale = interpolate(frame, [6.5 * fps, 7.8 * fps], [0.94, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
    output: "perceptual-scale",
  });

  // Closing fade to black on the last 1.4s
  const fadeOutBlack = interpolate(
    frame,
    [durationInFrames - 1.4 * fps, durationInFrames - 4],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill>
      <TerminalBackdrop />

      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          padding: "56px 88px 92px 88px",
        }}
      >
        <SceneHeader
          chapter="05"
          kicker="PENUTUP & DEPLOYMENT"
          title="KAFX Pola N Pro70 — Siap Live Execution"
          accent={THEME.emerald}
        />

        {/* Top 4 KPI summary strip */}
        <div style={{ display: "flex", gap: 22, marginBottom: 28 }}>
          <StaggerCard delaySec={0.4} accent={THEME.gold} style={{ flex: 1, padding: "22px 26px" }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.gold, fontWeight: 700, marginBottom: 6 }}>
              WIN RATE PUNCAK (OOS)
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 700, color: THEME.gold }}>
              <AnimatedStatNumber startFrame={Math.round(0.6 * fps)} durationSec={1.4} from={50} to={75.6} decimals={1} suffix="%" />
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
              XAUUSDc M30 No-Trail
            </div>
          </StaggerCard>

          <StaggerCard delaySec={0.7} accent={THEME.emerald} style={{ flex: 1, padding: "22px 26px" }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.emerald, fontWeight: 700, marginBottom: 6 }}>
              PROFIT FACTOR TERTINGGI
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 700, color: THEME.emerald }}>
              <AnimatedStatNumber startFrame={Math.round(0.9 * fps)} durationSec={1.4} from={1.0} to={1.54} decimals={2} />
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
              USTECc M15 LiveEA PreNY
            </div>
          </StaggerCard>

          <StaggerCard delaySec={1.0} accent={THEME.cyan} style={{ flex: 1, padding: "22px 26px" }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.cyan, fontWeight: 700, marginBottom: 6 }}>
              FREKUENSI MAKSIMAL
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 700, color: THEME.cyan }}>
              <AnimatedStatNumber startFrame={Math.round(1.2 * fps)} durationSec={1.4} from={0.5} to={3.92} decimals={2} />
              <span style={{ fontSize: 24 }}> /hari</span>
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
              1,932 trades USTECc M1
            </div>
          </StaggerCard>

          <StaggerCard delaySec={1.3} accent={THEME.emerald} style={{ flex: 1, padding: "22px 26px" }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.emerald, fontWeight: 700, marginBottom: 6 }}>
              MAX DRAWDOWN
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 54, fontWeight: 700, color: THEME.text }}>
              $0.64
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
              0.01% di $5,000 (0.10 lot)
            </div>
          </StaggerCard>
        </div>

        {/* Middle 3 Deployment Presets */}
        <div style={{ display: "flex", gap: 22, marginBottom: 28, flex: 1 }}>
          {checklist.map((item, idx) => (
            <StaggerCard
              key={item.num}
              delaySec={2.0 + idx * 0.65}
              accent={item.accent}
              style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "space-between", padding: "26px 28px" }}
            >
              <div>
                <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: item.accent, marginBottom: 10 }}>
                  PRESET {item.num}
                </div>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 26, fontWeight: 700, color: THEME.text, marginBottom: 12, lineHeight: 1.2 }}>
                  {item.title}
                </div>
                <div style={{ fontFamily: FONT_BODY, fontSize: 18, color: THEME.textSecondary, lineHeight: 1.55, marginBottom: 18 }}>
                  {item.desc}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                  {item.specs.map((sp) => (
                    <div
                      key={sp.k}
                      style={{
                        backgroundColor: "rgba(255,255,255,0.03)",
                        border: `1px solid ${THEME.border}`,
                        borderRadius: 10,
                        padding: "10px 14px",
                      }}
                    >
                      <div style={{ fontFamily: FONT_MONO, fontSize: 11, color: THEME.textMuted, marginBottom: 4 }}>
                        {sp.k}
                      </div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 16, fontWeight: 700, color: item.accent }}>
                        {sp.v}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
              <div
                style={{
                  marginTop: 18,
                  paddingTop: 14,
                  borderTop: `1px solid ${THEME.border}`,
                  fontFamily: FONT_MONO,
                  fontSize: 14,
                  fontWeight: 700,
                  color: item.accent,
                }}
              >
                ✓ TERUJI TRAIN + BLIND OOS
              </div>
            </StaggerCard>
          ))}
        </div>

        {/* Closing Brand Strip */}
        <div
          style={{
            opacity: brandOp,
            scale: brandScale,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "22px 36px",
            borderRadius: 18,
            background: "linear-gradient(90deg, rgba(0, 245, 168, 0.14) 0%, rgba(56, 189, 248, 0.12) 100%)",
            border: `1px solid ${THEME.emerald}`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
            <svg width={48} height={48} viewBox="0 0 58 58">
              <polygon
                points="29,3 53,16 53,42 29,55 5,42 5,16"
                fill={THEME.emeraldDim}
                stroke={THEME.emerald}
                strokeWidth={2.5}
              />
              <text
                x="50%"
                y="54%"
                textAnchor="middle"
                dominantBaseline="middle"
                fill={THEME.emerald}
                fontFamily={FONT_MONO}
                fontSize={24}
                fontWeight={700}
              >
                K
              </text>
            </svg>
            <div>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 28, fontWeight: 700, color: THEME.text }}>
                KAFX QUANT LAB • POLA N PRO70 BLUEPRINT
              </div>
              <div style={{ fontFamily: FONT_BODY, fontSize: 17, color: THEME.textSecondary }}>
                Data Exness Real-Tick Verified • Zero Curve-Fitting • Disiplin Eksekusi Otomatis
              </div>
            </div>
          </div>

          <div
            style={{
              fontFamily: FONT_MONO,
              fontSize: 18,
              fontWeight: 700,
              color: THEME.bg,
              backgroundColor: THEME.emerald,
              padding: "12px 24px",
              borderRadius: 12,
              letterSpacing: 1,
            }}
          >
            DEPLOY KE MT5 LIVE ✓
          </div>
        </div>
      </div>

      {/* Smooth Closing Black Fade */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundColor: "#000000",
          opacity: fadeOutBlack,
          zIndex: 80,
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
