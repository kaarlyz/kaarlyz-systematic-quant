import React from "react";
import { Composition } from "remotion";
import { KafxPola120 } from "./Composition";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="KafxPola120"
        component={KafxPola120}
        durationInFrames={3600}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{}}
      />
    </>
  );
};
