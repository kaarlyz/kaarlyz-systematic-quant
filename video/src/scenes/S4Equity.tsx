import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedStatNumber, SceneHeader, TerminalBackdrop } from "../components/MotionPrimitives";
import { BASE_EQUITY_CURVE, HF_EQUITY_CURVE } from "../data/metrics";
import { FONT_BODY, FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

// S4 — Real MT5 Equity Curve Comparison (690 frames = 23.0s)
export const S4Equity: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const SVG_W = 1660;
  const SVG_H = 440;
  const PAD_L = 82;
  const PAD_R = 110;
  const PAD_T = 58;
  const PAD_B = 54;

  const PLOT_W = SVG_W - PAD_L - PAD_R;
  const PLOT_H = SVG_H - PAD_T - PAD_B;
  const N = HF_EQUITY_CURVE.length; // 60 points (idx 38 = Apr 2026 Train/OOS boundary)
  const OOS_IDX = 38;

  const allVals = [...HF_EQUITY_CURVE, ...BASE_EQUITY_CURVE];
  const minV = Math.min(...allVals);
  const maxV = Math.max(...allVals);
  const range = maxV - minV;

  const toX = (i: number) => PAD_L + (i / (N - 1)) * PLOT_W;
  const toY = (v: number) => PAD_T + PLOT_H - ((v - minV) / range) * PLOT_H;

  // Draw curves smoothly from 1.6s to 11.2s
  const revealStart = 1.6 * fps;
  const revealDur = 9.6 * fps;
  const revealFloat = interpolate(frame, [revealStart, revealStart + revealDur], [0, N - 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });

  const floorIdx = Math.min(N - 1, Math.floor(revealFloat));
  const frac = revealFloat - floorIdx;
  const nextIdx = Math.min(N - 1, floorIdx + 1);

  const curHfVal = HF_EQUITY_CURVE[floorIdx] + (HF_EQUITY_CURVE[nextIdx] - HF_EQUITY_CURVE[floorIdx]) * frac;
  const curBaseVal = BASE_EQUITY_CURVE[floorIdx] + (BASE_EQUITY_CURVE[nextIdx] - BASE_EQUITY_CURVE[floorIdx]) * frac;
  const curTipX = toX(revealFloat);
  const curHfY = toY(curHfVal);
  const curBaseY = toY(curBaseVal);

  const buildPath = (curve: number[], tipVal: number) => {
    if (revealFloat < 0.05) return "";
    const pts = curve.slice(0, floorIdx + 1).map((v, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(v).toFixed(1)}`);
    pts.push(`L${curTipX.toFixed(1)},${toY(tipVal).toFixed(1)}`);
    return pts.join(" ");
  };

  const hfPath = buildPath(HF_EQUITY_CURVE, curHfVal);
  const basePath = buildPath(BASE_EQUITY_CURVE, curBaseVal);
  const hfAreaPath = hfPath
    ? `${hfPath} L${curTipX.toFixed(1)},${toY(0).toFixed(1)} L${toX(0).toFixed(1)},${toY(0).toFixed(1)} Z`
    : "";

  const oosSplitX = toX(OOS_IDX);
  const crossedOos = revealFloat >= OOS_IDX;
  const oosZoneOp = interpolate(frame, [6.5 * fps, 7.6 * fps], [0, crossedOos ? 1 : 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const gridVals = [-2, 0, 2, 4, 6, 8];
  const gridOp = interpolate(frame, [0.8 * fps, 1.5 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const calloutOp = interpolate(frame, [11.6 * fps, 12.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const badgeOp = interpolate(frame, [10.8 * fps, 11.8 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const endOp = interpolate(frame, [11.0 * fps, 11.8 * fps], [0, 1], {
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
          padding: "56px 84px 92px 84px",
        }}
      >
        <SceneHeader
          chapter="03"
          kicker="BUKTI REAL-TICK MT5 (493 HARI TRADING)"
          title="Kurva Ekuitas Nyata: HF Peak1320 vs M1 Base"
          accent={THEME.emerald}
        />

        {/* Legend & Live Ticker */}
        <div
          style={{
            display: "flex",
            gap: 36,
            marginBottom: 18,
            opacity: gridOp,
            alignItems: "center",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 40, height: 4, backgroundColor: THEME.emerald, borderRadius: 2 }} />
            <span style={{ fontFamily: FONT_MONO, fontSize: 17, color: THEME.emerald, fontWeight: 700 }}>
              HF Peak1320 TF4 Max2 (WR 73.0% • PF 1.33)
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 40, height: 4, backgroundColor: THEME.coral, borderRadius: 2 }} />
            <span style={{ fontFamily: FONT_BODY, fontSize: 17, color: THEME.coral, fontWeight: 600 }}>
              M1 Base Tanpa Filter (WR 40.9%)
            </span>
          </div>
          <div
            style={{
              marginLeft: "auto",
              fontFamily: FONT_MONO,
              fontSize: 20,
              fontWeight: 700,
              color: THEME.text,
              backgroundColor: THEME.bgCard,
              border: `1px solid ${THEME.borderBright}`,
              padding: "6px 18px",
              borderRadius: 10,
            }}
          >
            LIVE DELTA (@0.10 LOT):{" "}
            <span style={{ color: curHfVal >= 0 ? THEME.emerald : THEME.coral }}>
              {curHfVal >= 0 ? `+$${curHfVal.toFixed(2)}` : `-$${Math.abs(curHfVal).toFixed(2)}`}
            </span>
          </div>
        </div>

        {/* SVG Chart Card */}
        <div
          style={{
            backgroundColor: THEME.bgCard,
            border: `1px solid ${THEME.borderBright}`,
            borderRadius: 20,
            position: "relative",
            overflow: "hidden",
            flex: 1,
          }}
        >
          <svg width="100%" height="100%" viewBox={`0 0 ${SVG_W} ${SVG_H}`}>
            <defs>
              <linearGradient id="hfAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={THEME.emerald} stopOpacity={0.28} />
                <stop offset="100%" stopColor={THEME.emerald} stopOpacity={0.0} />
              </linearGradient>
            </defs>

            {/* OOS shaded highlight zone */}
            <rect
              x={oosSplitX}
              y={PAD_T}
              width={SVG_W - PAD_R - oosSplitX}
              height={PLOT_H}
              fill="rgba(56, 189, 248, 0.08)"
              opacity={oosZoneOp}
            />

            {/* Grid lines */}
            {gridVals.map((v) => (
              <g key={v} opacity={gridOp}>
                <line
                  x1={PAD_L}
                  y1={toY(v)}
                  x2={SVG_W - PAD_R}
                  y2={toY(v)}
                  stroke={v === 0 ? "rgba(255,255,255,0.24)" : "rgba(255,255,255,0.08)"}
                  strokeWidth={v === 0 ? 1.8 : 1}
                />
                <text
                  x={PAD_L - 12}
                  y={toY(v) + 5}
                  textAnchor="end"
                  fill={v === 0 ? THEME.textSecondary : THEME.textMuted}
                  fontFamily={FONT_MONO}
                  fontSize={15}
                  fontWeight={600}
                >
                  {v >= 0 ? `+$${v}` : `-$${Math.abs(v)}`}
                </text>
              </g>
            ))}

            {/* OOS split line at idx=38 (Apr 2026) */}
            <g opacity={gridOp}>
              <line
                x1={oosSplitX}
                y1={24}
                x2={oosSplitX}
                y2={SVG_H - PAD_B}
                stroke={THEME.cyan}
                strokeWidth={2}
                strokeDasharray="8 5"
              />
              <text x={oosSplitX - 12} y={34} textAnchor="end" fill={THEME.textSecondary} fontFamily={FONT_MONO} fontSize={15} fontWeight={700}>
                TRAIN (1,246 trades • WR 72.7%)
              </text>
              <text x={oosSplitX + 12} y={34} textAnchor="start" fill={THEME.cyan} fontFamily={FONT_MONO} fontSize={15} fontWeight={700}>
                BLIND OOS (686 trades • WR 73.6%) →
              </text>
            </g>

            {/* X-axis dates */}
            {[
              { i: 0, label: "Jan 2025" },
              { i: 12, label: "Jun 2025" },
              { i: 25, label: "Nov 2025" },
              { i: 38, label: "Apr 2026 (OOS)" },
              { i: 49, label: "Aug 2026" },
              { i: 59, label: "Nov 2026" },
            ].map(({ i, label }) => (
              <text
                key={label}
                x={toX(i)}
                y={SVG_H - 14}
                textAnchor="middle"
                fill={i === 38 ? THEME.cyan : THEME.textMuted}
                fontFamily={FONT_MONO}
                fontSize={14}
                fontWeight={i === 38 ? 700 : 500}
                opacity={gridOp}
              >
                {label}
              </text>
            ))}

            {/* HF Area fill */}
            {hfAreaPath && <path d={hfAreaPath} fill="url(#hfAreaGrad)" />}

            {/* Base curve */}
            {basePath && (
              <path
                d={basePath}
                fill="none"
                stroke={THEME.coral}
                strokeWidth={3}
                strokeOpacity={0.8}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            )}

            {/* HF curve */}
            {hfPath && (
              <path
                d={hfPath}
                fill="none"
                stroke={THEME.emerald}
                strokeWidth={4.5}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            )}

            {/* Active tracking crosshair */}
            {revealFloat > 0.1 && revealFloat < N - 1.2 && (
              <g>
                <line x1={curTipX} y1={PAD_T} x2={curTipX} y2={SVG_H - PAD_B} stroke="rgba(255,255,255,0.2)" strokeWidth={1.5} />
                <circle cx={curTipX} cy={curBaseY} r={5} fill={THEME.coral} />
                <circle cx={curTipX} cy={curHfY} r={8} fill={THEME.emerald} />
                <circle cx={curTipX} cy={curHfY} r={14} fill={THEME.emerald} opacity={0.25} />
              </g>
            )}

            {/* Endpoint labels */}
            {revealFloat >= N - 1.2 && (
              <g opacity={endOp}>
                <circle cx={toX(N - 1)} cy={toY(HF_EQUITY_CURVE[N - 1])} r={7} fill={THEME.emerald} />
                <rect x={toX(N - 1) + 12} y={toY(HF_EQUITY_CURVE[N - 1]) - 18} width={90} height={34} rx={7} fill={THEME.emerald} />
                <text x={toX(N - 1) + 57} y={toY(HF_EQUITY_CURVE[N - 1]) + 4} textAnchor="middle" fill={THEME.bg} fontFamily={FONT_MONO} fontSize={16} fontWeight={700}>
                  +$7.73
                </text>

                <circle cx={toX(N - 1)} cy={toY(BASE_EQUITY_CURVE[N - 1])} r={6} fill={THEME.coral} />
                <rect x={toX(N - 1) + 12} y={toY(BASE_EQUITY_CURVE[N - 1]) - 16} width={90} height={32} rx={7} fill={THEME.coral} />
                <text x={toX(N - 1) + 57} y={toY(BASE_EQUITY_CURVE[N - 1]) + 5} textAnchor="middle" fill="#fff" fontFamily={FONT_MONO} fontSize={16} fontWeight={700}>
                  +$2.44
                </text>
              </g>
            )}
          </svg>

          {/* Post-reveal summary callout in clean top-left zone */}
          <div
            style={{
              position: "absolute",
              top: 28,
              left: 110,
              backgroundColor: "rgba(13, 21, 38, 0.92)",
              border: `1px solid ${THEME.emerald}`,
              borderRadius: 14,
              padding: "14px 22px",
              opacity: calloutOp,
              boxShadow: "0 12px 32px rgba(0, 0, 0, 0.5)",
            }}
          >
            <div style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: THEME.emerald, letterSpacing: 1.5, marginBottom: 4 }}>
              HASIL ANTI OVERFITTING
            </div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, color: THEME.text }}>
              WR OOS (73.6%) &gt; WR Train (72.7%)
            </div>
            <div style={{ fontFamily: FONT_BODY, fontSize: 15, color: THEME.textSecondary }}>
              Max DD cuma $0.64 (0.01% di $5,000) • 3.2× Net Profit Base
            </div>
          </div>
        </div>

        {/* Bottom Stats Bar */}
        <div
          style={{
            display: "flex",
            gap: 16,
            marginTop: 22,
            alignItems: "center",
            opacity: badgeOp,
          }}
        >
          {[
            { label: "1,932 Trades", color: THEME.emerald },
            { label: "3.92 / hari", color: THEME.cyan },
            { label: "Max DD $0.64", color: THEME.gold },
            { label: "PF 1.33 (OOS 1.36)", color: THEME.emerald },
            { label: "RR 1:0.48", color: THEME.cyan },
          ].map((b) => (
            <div
              key={b.label}
              style={{
                fontFamily: FONT_MONO,
                fontSize: 16,
                fontWeight: 700,
                color: b.color,
                backgroundColor: `${b.color}18`,
                border: `1px solid ${b.color}55`,
                borderRadius: 10,
                padding: "9px 18px",
              }}
            >
              {b.label}
            </div>
          ))}

          <div
            style={{
              marginLeft: "auto",
              fontFamily: FONT_DISPLAY,
              fontSize: 42,
              fontWeight: 700,
              color: THEME.emerald,
            }}
          >
            <AnimatedStatNumber
              startFrame={Math.round(10.8 * fps)}
              durationSec={1.4}
              from={40.9}
              to={73.0}
              decimals={1}
              suffix="% WR"
            />
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
