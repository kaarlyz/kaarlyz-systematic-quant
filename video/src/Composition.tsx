import React from "react";
import { Audio } from "@remotion/media";
import { TransitionSeries, linearTiming, pushCut, springTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { AbsoluteFill, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { GlobalHudRibbon } from "./components/MotionPrimitives";
import { S1Intro } from "./scenes/S1Intro";
import { S2Problem } from "./scenes/S2Problem";
import { S3Method } from "./scenes/S3Method";
import { S4Equity } from "./scenes/S4Equity";
import { S5Benchmarks } from "./scenes/S5Benchmarks";
import { S6Outro } from "./scenes/S6Outro";

const TRANSITION_FRAMES = 15;

const AmbientBed: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  return (
    <Audio
      name="Ambient Quant Soundtrack"
      src={staticFile("ambient_quant.mp3")}
      durationInFrames={durationInFrames}
      volume={interpolate(
        frame,
        [0, 1.5 * fps, durationInFrames - 2.0 * fps, durationInFrames],
        [0, 0.45, 0.45, 0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
      )}
    />
  );
};

const HudFadeOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const hudOpacity = interpolate(
    frame,
    [0, 0.5 * fps, durationInFrames - 1.4 * fps, durationInFrames - 4],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div style={{ position: "absolute", inset: 0, opacity: hudOpacity, pointerEvents: "none", zIndex: 50 }}>
      <GlobalHudRibbon />
    </div>
  );
};

const SoundDesignLayer: React.FC = () => {
  const cutFrames = [520, 1120, 1795, 2470, 3040];
  const chimeFrames = [64, 1470, 2030, 3055];
  const tickFrames = [1142, 2492];

  return (
    <>
      <AmbientBed />
      {cutFrames.map((f) => (
        <Audio
          key={`whoosh-${f}`}
          name={`Transition Whoosh ${f}`}
          src={staticFile("sfx_whoosh.wav")}
          from={f}
          durationInFrames={22}
          volume={0.34}
        />
      ))}
      {chimeFrames.map((f) => (
        <Audio
          key={`chime-${f}`}
          name={`Milestone Chime ${f}`}
          src={staticFile("sfx_chime.wav")}
          from={f}
          durationInFrames={26}
          volume={0.42}
        />
      ))}
      {tickFrames.map((f) => (
        <Audio
          key={`tick-${f}`}
          name={`UI Tick ${f}`}
          src={staticFile("sfx_tick.wav")}
          from={f}
          durationInFrames={10}
          volume={0.22}
        />
      ))}
    </>
  );
};

/**
 * Main 2-minute (3600 frames @ 30fps) KAFX Pola N Pro70 blueprint showcase.
 * Scene durations sum: 540 + 615 + 690 + 690 + 585 + 555 = 3675
 * Minus 5 x 15f transitions = 3600 frames exact.
 */
export const KafxPola120: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#070B14" }}>
      <SoundDesignLayer />

      <TransitionSeries>
        <TransitionSeries.Sequence name="01 Intro & Hook" durationInFrames={540}>
          <S1Intro />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={fade()}
          timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
        />

        <TransitionSeries.Sequence name="02 Masalah & Matematika" durationInFrames={615}>
          <S2Problem />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={slide({ direction: "from-right" })}
          timing={springTiming({ config: { damping: 200 }, durationInFrames: TRANSITION_FRAMES })}
        />

        <TransitionSeries.Sequence name="03 Metode & Hourly Edge" durationInFrames={690}>
          <S3Method />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={pushCut({ flashColor: "#38BDF8", flashOpacity: 0.14 })}
          timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
        />

        <TransitionSeries.Sequence name="04 Equity Curve MT5" durationInFrames={690}>
          <S4Equity />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={wipe({ direction: "from-left" })}
          timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
        />

        <TransitionSeries.Sequence name="05 Benchmarks & OOS" durationInFrames={585}>
          <S5Benchmarks />
        </TransitionSeries.Sequence>

        <TransitionSeries.Transition
          presentation={fade()}
          timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
        />

        <TransitionSeries.Sequence name="06 Deployment & Outro" durationInFrames={555}>
          <S6Outro />
        </TransitionSeries.Sequence>
      </TransitionSeries>

      <HudFadeOverlay />
    </AbsoluteFill>
  );
};
