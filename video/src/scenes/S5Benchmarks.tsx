import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedStatNumber, SceneHeader, StaggerCard, TerminalBackdrop } from "../components/MotionPrimitives";
import { BENCHMARKS } from "../data/metrics";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

// S5 — 4 Benchmark Setups (585 frames = 19.5s)
export const S5Benchmarks: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Sequential highlight across cards 0..3 from 6.5s to 17.5s
  const focusSlot = Math.floor((frame - 6.5 * fps) / (2.5 * fps));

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
          chapter="04"
          kicker="HASIL TERVALIDASI"
          title="4 Setup Pro70 — Train & Blind Out-of-Sample"
          accent={THEME.gold}
        />

        {/* 2×2 grid */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 24,
            flex: 1,
          }}
        >
          {BENCHMARKS.map((bm, i) => {
            const delaySec = 0.45 + i * 0.35;
            const barW = interpolate(
              frame,
              [(delaySec + 0.6) * fps, (delaySec + 2.0) * fps],
              [0, bm.proWr],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) }
            );
            const baseBarW = interpolate(
              frame,
              [(delaySec + 0.4) * fps, (delaySec + 1.5) * fps],
              [0, bm.baseWr],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) }
            );
            const lift = (bm.proWr - bm.baseWr).toFixed(1);
            const isSpotlight = focusSlot === i && frame >= 6.5 * fps && frame < 16.5 * fps;

            return (
              <StaggerCard
                key={bm.label}
                delaySec={delaySec}
                accent={bm.accent}
                style={{
                  padding: "24px 30px",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  boxShadow: isSpotlight ? `0 0 36px ${bm.accent}44` : "0 20px 50px rgba(0, 0, 0, 0.45)",
                }}
              >
                {/* Header row */}
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                  <div>
                    <div
                      style={{
                        fontFamily: FONT_MONO,
                        fontSize: 18,
                        fontWeight: 700,
                        color: bm.accent,
                        marginBottom: 4,
                      }}
                    >
                      {bm.label}
                    </div>
                    <div style={{ fontFamily: FONT_BODY, fontSize: 16, color: THEME.textSecondary }}>
                      {bm.tag}
                    </div>
                  </div>
                  <div
                    style={{
                      fontFamily: FONT_MONO,
                      fontSize: 15,
                      fontWeight: 700,
                      color: THEME.bg,
                      backgroundColor: bm.accent,
                      borderRadius: 8,
                      padding: "5px 12px",
                    }}
                  >
                    +{lift}% WR Lift
                  </div>
                </div>

                {/* Main WR + Metrics */}
                <div style={{ display: "flex", alignItems: "flex-end", gap: 22, margin: "8px 0" }}>
                  <div
                    style={{
                      fontFamily: FONT_DISPLAY,
                      fontSize: 64,
                      fontWeight: 700,
                      color: bm.accent,
                      lineHeight: 1,
                      letterSpacing: -2,
                    }}
                  >
                    <AnimatedStatNumber
                      startFrame={Math.round((delaySec + 0.6) * fps)}
                      durationSec={1.4}
                      from={bm.baseWr}
                      to={bm.proWr}
                      decimals={1}
                      suffix="%"
                    />
                  </div>
                  <div style={{ display: "flex", gap: 16, paddingBottom: 6 }}>
                    <div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.textMuted }}>BLIND OOS WR</div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 700, color: THEME.text }}>
                        {bm.oosWr.toFixed(1)}%
                      </div>
                    </div>
                    <div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.textMuted }}>PROFIT FACTOR</div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 700, color: bm.accent }}>
                        {bm.pf}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: THEME.textMuted }}>FREKUENSI</div>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 700, color: THEME.text }}>
                        {bm.freq}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Comparison Bars */}
                <div>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontFamily: FONT_MONO,
                      fontSize: 14,
                      color: THEME.textSecondary,
                      marginBottom: 4,
                    }}
                  >
                    <span>Base WR</span>
                    <span>{bm.baseWr.toFixed(1)}%</span>
                  </div>
                  <div
                    style={{
                      height: 8,
                      backgroundColor: "rgba(255,255,255,0.08)",
                      borderRadius: 4,
                      overflow: "hidden",
                      marginBottom: 10,
                    }}
                  >
                    <div
                      style={{
                        height: "100%",
                        width: `${baseBarW}%`,
                        backgroundColor: "rgba(255,255,255,0.25)",
                        borderRadius: 4,
                      }}
                    />
                  </div>

                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontFamily: FONT_MONO,
                      fontSize: 14,
                      fontWeight: 700,
                      color: bm.accent,
                      marginBottom: 4,
                    }}
                  >
                    <span>Pro70 WR</span>
                    <span>{bm.proWr.toFixed(1)}%</span>
                  </div>
                  <div
                    style={{
                      height: 12,
                      backgroundColor: "rgba(255,255,255,0.08)",
                      borderRadius: 6,
                      overflow: "hidden",
                    }}
                  >
                    <div
                      style={{
                        height: "100%",
                        width: `${barW}%`,
                        background: `linear-gradient(90deg, ${bm.accent}99 0%, ${bm.accent} 100%)`,
                        borderRadius: 6,
                      }}
                    />
                  </div>
                </div>
              </StaggerCard>
            );
          })}
        </div>

        {/* Bottom KPI Summary Row */}
        <div
          style={{
            marginTop: 22,
            display: "flex",
            justifyContent: "center",
            gap: 72,
            opacity: interpolate(frame, [4.8 * fps, 5.8 * fps], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
          }}
        >
          {[
            { label: "MAX OOS WR", value: "75.6%", color: THEME.gold },
            { label: "MAX PROFIT FACTOR", value: "1.54", color: THEME.emerald },
            { label: "MAX FREKUENSI", value: "3.92/hari", color: THEME.cyan },
            { label: "MIN OOS WR", value: "73.6%", color: THEME.emerald },
          ].map((s) => (
            <div key={s.label} style={{ textAlign: "center" }}>
              <div style={{ fontFamily: FONT_DISPLAY, fontSize: 34, fontWeight: 700, color: s.color }}>
                {s.value}
              </div>
              <div style={{ fontFamily: FONT_MONO, fontSize: 14, color: THEME.textSecondary, letterSpacing: 1.5 }}>
                {s.label}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
