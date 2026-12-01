import { loadFont as loadDisplay } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadBody } from "@remotion/google-fonts/PlusJakartaSans";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

const display = loadDisplay("normal", {
  weights: ["600", "700"],
  subsets: ["latin"],
});

const body = loadBody("normal", {
  weights: ["400", "600", "700", "800"],
  subsets: ["latin"],
});

const mono = loadMono("normal", {
  weights: ["500", "700"],
  subsets: ["latin"],
});

export const FONT_DISPLAY = display.fontFamily;
export const FONT_BODY = body.fontFamily;
export const FONT_MONO = mono.fontFamily;
