import React from "react";
import { Easing, Interactive, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_DISPLAY, FONT_MONO } from "../fonts";
import { THEME } from "../theme";

export const TerminalBackdrop: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const shiftX = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, -64], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const pulse = interpolate(
    frame % 180,
    [0, 90, 180],
    [0.14, 0.24, 0.14],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "absolute",
        inset: 0,
        backgroundColor: THEME.bg,
        overflow: "hidden",
        pointerEvents: "none",
      }}
    >
      {/* Subtle drifting institutional terminal grid */}
      <div
        style={{
          position: "absolute",
          inset: -120,
          backgroundImage: `linear-gradient(to right, rgba(56, 189, 248, 0.05) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(56, 189, 248, 0.05) 1px, transparent 1px)`,
          backgroundSize: "64px 64px",
          translate: `${shiftX}px 0px`,
        }}
      />
      {/* Ambient top-right emerald glow */}
      <div
        style={{
          position: "absolute",
          top: -260,
          right: -180,
          width: 900,
          height: 900,
          borderRadius: "50%",
          background: `radial-gradient(circle, rgba(0, 245, 168, ${pulse}) 0%, rgba(0, 245, 168, 0) 68%)`,
        }}
      />
      {/* Ambient bottom-left cyan glow */}
      <div
        style={{
          position: "absolute",
          bottom: -300,
          left: -180,
          width: 920,
          height: 920,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(56, 189, 248, 0.14) 0%, rgba(56, 189, 248, 0) 70%)",
        }}
      />
    </div>
  );
};

export const SceneHeader: React.FC<{
  readonly chapter: string;
  readonly kicker: string;
  readonly title: string;
  readonly accent?: string;
}> = ({ chapter, kicker, title, accent = THEME.emerald }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <div style={{ marginBottom: 34 }}>
      <Interactive.Div
        name="Chapter Badge"
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 14,
          marginBottom: 14,
          opacity: interpolate(frame, [0, 0.35 * fps], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          translate: interpolate(frame, [0, 0.45 * fps], ["-18px 0px", "0px 0px"], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      >
        <span
          style={{
            fontFamily: FONT_MONO,
            fontSize: 20,
            fontWeight: 700,
            color: THEME.bg,
            backgroundColor: accent,
            padding: "6px 14px",
            borderRadius: 6,
            letterSpacing: 1.5,
          }}
        >
          {chapter}
        </span>
        <span
          style={{
            fontFamily: FONT_MONO,
            fontSize: 20,
            fontWeight: 600,
            color: accent,
            letterSpacing: 2.2,
            textTransform: "uppercase",
          }}
        >
          {kicker}
        </span>
      </Interactive.Div>

      <Interactive.Div
        name="Scene Headline"
        style={{
          fontFamily: FONT_DISPLAY,
          fontSize: 64,
          fontWeight: 700,
          lineHeight: 1.08,
          color: THEME.text,
          letterSpacing: -1.4,
          opacity: interpolate(frame, [0.08 * fps, 0.55 * fps], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
          translate: interpolate(frame, [0.08 * fps, 0.6 * fps], ["0px 24px", "0px 0px"], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      >
        {title}
      </Interactive.Div>
    </div>
  );
};

export const AnimatedStatNumber: React.FC<{
  readonly startFrame?: number;
  readonly durationSec?: number;
  readonly from: number;
  readonly to: number;
  readonly decimals?: number;
  readonly suffix?: string;
  readonly prefix?: string;
  readonly style?: React.CSSProperties;
}> = ({
  startFrame = 0,
  durationSec = 1.1,
  from,
  to,
  decimals = 1,
  suffix = "",
  prefix = "",
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const val = interpolate(
    frame,
    [startFrame, startFrame + durationSec * fps],
    [from, to],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.bezier(0.16, 1, 0.3, 1),
    }
  );

  return (
    <span style={{ fontVariantNumeric: "tabular-nums", ...style }}>
      {prefix}
      {val.toFixed(decimals)}
      {suffix}
    </span>
  );
};

export const StaggerCard: React.FC<{
  readonly delaySec: number;
  readonly accent?: string;
  readonly children: React.ReactNode;
  readonly style?: React.CSSProperties;
}> = ({ delaySec, accent = THEME.borderBright, children, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const d = delaySec * fps;

  return (
    <div
      style={{
        backgroundColor: THEME.bgCard,
        border: `1px solid ${accent}`,
        borderRadius: 20,
        padding: "28px 32px",
        boxShadow: "0 20px 50px rgba(0, 0, 0, 0.45)",
        opacity: interpolate(frame, [d, d + 0.4 * fps], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        }),
        translate: interpolate(frame, [d, d + 0.55 * fps], ["0px 30px", "0px 0px"], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.bezier(0.16, 1, 0.3, 1),
        }),
        scale: interpolate(frame, [d, d + 0.55 * fps], [0.96, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.bezier(0.16, 1, 0.3, 1),
          output: "perceptual-scale",
        }),
        ...style,
      }}
    >
      {children}
    </div>
  );
};

export const GlobalHudRibbon: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const progressPct = interpolate(frame, [0, durationInFrames - 1], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const secs = Math.floor(frame / fps);
  const mm = String(Math.floor(secs / 60)).padStart(2, "0");
  const ss = String(secs % 60).padStart(2, "0");

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 50,
        paddingTop: 28,
        background: "linear-gradient(180deg, rgba(7, 11, 20, 0) 0%, rgba(7, 11, 20, 0.92) 70%)",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "0 88px 16px 88px",
          fontFamily: FONT_MONO,
          fontSize: 17,
          color: THEME.textSecondary,
        }}
      >
        <span>KAFX QUANT LAB • POLA N PRO70 BLUEPRINT</span>
        <span>
          EXNESS REAL-TICK VERIFIED • {mm}:{ss} / 02:00
        </span>
      </div>
      <div style={{ height: 5, width: "100%", backgroundColor: "rgba(255,255,255,0.08)" }}>
        <div
          style={{
            height: "100%",
            width: `${progressPct}%`,
            background: `linear-gradient(90deg, ${THEME.cyan} 0%, ${THEME.emerald} 100%)`,
          }}
        />
      </div>
    </div>
  );
};
