import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedStatNumber, TerminalBackdrop } from "../components/MotionPrimitives";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

const PILLARS = [
  { tag: "FREKUENSI TINGGI", val: "3.92 / hari", sub: "1,932 trades USTECc M1", color: THEME.emerald },
  { tag: "BLIND OUT-OF-SAMPLE", val: "73.6% – 75.6%", sub: "Apr–Nov 2026 data baru", color: THEME.cyan },
  { tag: "RISK GUARD", val: "Max DD 0.01%", sub: "BE Lock + No-Trail Ready", color: THEME.gold },
  { tag: "VERIFIKASI", val: "Every-Tick MT5", sub: "Real Exness Spread & Tick", color: THEME.emerald },
];

// S1 — Intro/Opening (540 frames = 18.0s)
export const S1Intro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const barH = interpolate(frame, [0, 0.7 * fps], [96, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const logoOp = interpolate(frame, [0.15 * fps, 0.65 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const logoScale = interpolate(frame, [0.15 * fps, 0.8 * fps], [0.85, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
    output: "perceptual-scale",
  });

  const headlineOp = interpolate(frame, [0.5 * fps, 1.3 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const headlineY = interpolate(frame, [0.5 * fps, 1.4 * fps], [48, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const subOp = interpolate(frame, [1.4 * fps, 2.2 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const gaugeWrapOp = interpolate(frame, [2.1 * fps, 2.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const r = 76;
  const circ = 2 * Math.PI * r;
  const gaugeProgress = interpolate(frame, [2.2 * fps, 4.0 * fps], [0, 0.73], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const dashOffset = circ * (1 - gaugeProgress);

  const ringRotate = interpolate(frame, [0, 18 * fps], [0, 210], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const ruleW = interpolate(frame, [3.0 * fps, 4.3 * fps], [0, 760], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  const heroDrift = interpolate(frame, [4 * fps, 18 * fps], [1, 1.025], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const dots = Array.from({ length: 18 }, (_, i) => i);
  const baseX = [90, 180, 320, 490, 660, 820, 960, 1130, 1310, 1460, 1630, 1760, 1830, 230, 590, 1080, 1510, 1850];
  const baseY = [110, 880, 190, 820, 140, 870, 210, 95, 890, 170, 85, 850, 490, 530, 290, 690, 570, 310];

  return (
    <AbsoluteFill>
      <TerminalBackdrop />

      {dots.map((i) => {
        const blink = interpolate((frame + i * 11) % 90, [0, 45, 90], [0.12, 0.65, 0.12], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: baseX[i],
              top: baseY[i],
              width: 4,
              height: 4,
              borderRadius: "50%",
              backgroundColor: i % 3 === 0 ? THEME.emerald : i % 3 === 1 ? THEME.cyan : THEME.gold,
              opacity: blink,
            }}
          />
        );
      })}

      <div
        style={{
          position: "absolute",
          inset: "0 96px 88px 96px",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          scale: heroDrift,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 18,
            marginBottom: 28,
            opacity: logoOp,
            scale: logoScale,
          }}
        >
          <svg width={58} height={58} viewBox="0 0 58 58">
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
          <span
            style={{
              fontFamily: FONT_MONO,
              fontSize: 22,
              fontWeight: 700,
              letterSpacing: 4.5,
              color: THEME.emerald,
            }}
          >
            KAFX QUANT LAB
          </span>
        </div>

        <div
          style={{
            opacity: headlineOp,
            translate: `0px ${headlineY}px`,
            textAlign: "center",
            marginBottom: 20,
          }}
        >
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 98,
              fontWeight: 700,
              lineHeight: 0.98,
              letterSpacing: -3,
              color: THEME.text,
            }}
          >
            POLA N <span style={{ color: THEME.emerald }}>PRO70</span>
          </div>
          <div
            style={{
              fontFamily: FONT_DISPLAY,
              fontSize: 78,
              fontWeight: 700,
              lineHeight: 1.04,
              letterSpacing: -2,
              color: THEME.cyan,
            }}
          >
            QUANT BLUEPRINT
          </div>
        </div>

        <div
          style={{
            fontFamily: FONT_BODY,
            fontSize: 28,
            fontWeight: 600,
            color: THEME.textSecondary,
            letterSpacing: 0.3,
            marginBottom: 40,
            opacity: subOp,
            textAlign: "center",
          }}
        >
          High-Frequency Scalping × Engineered Win Rate × Blind Out-of-Sample
        </div>

        <div
          style={{
            opacity: gaugeWrapOp,
            display: "flex",
            alignItems: "center",
            gap: 36,
            padding: "24px 42px",
            backgroundColor: THEME.bgCard,
            border: `1px solid ${THEME.borderBright}`,
            borderRadius: 24,
            boxShadow: "0 24px 60px rgba(0, 0, 0, 0.55)",
            marginBottom: 32,
          }}
        >
          <div style={{ position: "relative", width: 176, height: 176 }}>
            <svg width={176} height={176} viewBox="0 0 176 176">
              <circle
                cx={88}
                cy={88}
                r={84}
                fill="none"
                stroke="rgba(56, 189, 248, 0.28)"
                strokeWidth={1.5}
                strokeDasharray="6 8"
                style={{
                  transformOrigin: "88px 88px",
                  rotate: `${ringRotate}deg`,
                }}
              />
              <circle
                cx={88}
                cy={88}
                r={r}
                fill="none"
                stroke="rgba(255,255,255,0.08)"
                strokeWidth={10}
              />
              <circle
                cx={88}
                cy={88}
                r={r}
                fill="none"
                stroke={THEME.emerald}
                strokeWidth={10}
                strokeLinecap="round"
                strokeDasharray={circ}
                strokeDashoffset={dashOffset}
                transform="rotate(-90 88 88)"
              />
            </svg>
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: FONT_DISPLAY,
                fontSize: 42,
                fontWeight: 700,
                color: THEME.emerald,
              }}
            >
              <AnimatedStatNumber
                startFrame={Math.round(2.2 * fps)}
                durationSec={1.6}
                from={45.0}
                to={73.0}
                decimals={1}
                suffix="%"
              />
            </div>
          </div>

          <div>
            <div
              style={{
                fontFamily: FONT_MONO,
                fontSize: 18,
                fontWeight: 700,
                color: THEME.emerald,
                letterSpacing: 2.2,
                marginBottom: 8,
              }}
            >
              VERIFIED WIN RATE
            </div>
            <div
              style={{
                fontFamily: FONT_DISPLAY,
                fontSize: 42,
                fontWeight: 700,
                color: THEME.text,
                lineHeight: 1.12,
                marginBottom: 8,
              }}
            >
              USTECc &amp; XAUUSDc
            </div>
            <div
              style={{
                fontFamily: FONT_BODY,
                fontSize: 20,
                color: THEME.textSecondary,
              }}
            >
              2–3 Tahun Exness Strategy Tester • Model Every-Tick
            </div>
          </div>
        </div>

        <div
          style={{
            height: 2,
            width: ruleW,
            background: `linear-gradient(90deg, transparent, ${THEME.emerald}, ${THEME.cyan}, transparent)`,
            marginBottom: 28,
          }}
        />

        <div style={{ display: "flex", gap: 20, width: "100%", maxWidth: 1520 }}>
          {PILLARS.map((p, idx) => {
            const start = (4.6 + idx * 0.7) * fps;
            const op = interpolate(frame, [start, start + 0.45 * fps], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            const ty = interpolate(frame, [start, start + 0.55 * fps], [24, 0], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
              easing: Easing.bezier(0.16, 1, 0.3, 1),
            });
            const pulseStart = (9.2 + idx * 1.6) * fps;
            const pulseGlow = interpolate(
              frame,
              [pulseStart, pulseStart + 0.5 * fps, pulseStart + 1.4 * fps],
              [0, 1, 0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            return (
              <div
                key={p.tag}
                style={{
                  flex: 1,
                  backgroundColor: THEME.bgCard,
                  border: `1px solid ${pulseGlow > 0.2 ? p.color : THEME.border}`,
                  borderRadius: 16,
                  padding: "18px 22px",
                  opacity: op,
                  translate: `0px ${ty}px`,
                  boxShadow: pulseGlow > 0.1 ? `0 0 28px rgba(0, 245, 168, ${0.28 * pulseGlow})` : "none",
                }}
              >
                <div
                  style={{
                    fontFamily: FONT_MONO,
                    fontSize: 14,
                    fontWeight: 700,
                    color: p.color,
                    letterSpacing: 1.5,
                    marginBottom: 6,
                  }}
                >
                  {p.tag}
                </div>
                <div
                  style={{
                    fontFamily: FONT_DISPLAY,
                    fontSize: 28,
                    fontWeight: 700,
                    color: THEME.text,
                    marginBottom: 4,
                  }}
                >
                  {p.val}
                </div>
                <div
                  style={{
                    fontFamily: FONT_BODY,
                    fontSize: 16,
                    color: THEME.textSecondary,
                  }}
                >
                  {p.sub}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: barH, backgroundColor: "#000" }} />
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: barH, backgroundColor: "#000" }} />
    </AbsoluteFill>
  );
};
