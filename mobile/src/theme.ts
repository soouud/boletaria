import { Platform } from "react-native";

export const SERIF_FONT = Platform.select({
  ios: "Georgia",
  android: "serif",
  default: "Georgia",
});

export const THEME = {
  // Alpine Slate Pro + Forest Moss editorial identity (used by Boletaria Studio 3D)
  bg: "#101513",
  panel: "#171D1B",
  panelSoft: "#1E2623",
  panelGlass: "rgba(21, 27, 25, 0.94)",
  border: "rgba(244, 241, 232, 0.12)",
  borderStrong: "rgba(244, 241, 232, 0.24)",
  text: "#F4F1E8",
  textSoft: "#C8C4BA",
  muted: "#8E9992",

  moss: "#3B5B46",
  mossDark: "#2C4635",
  accent: "#2EA374",
  accentBright: "#6EE7B7",
  accentSoft: "rgba(46, 163, 116, 0.16)",
  accentBorder: "rgba(110, 231, 183, 0.36)",

  // Pink highlight for favorite circular zones
  pink: "#EC4899",
  pinkBright: "#F9A8D4",
  pinkSoft: "rgba(236, 72, 153, 0.18)",
  pinkBorder: "rgba(244, 114, 182, 0.55)",

  // Warm chestnut dot & alerts
  chestnut: "#8B5A33",
  chestnutBright: "#B87B4B",
  terracotta: "#DF7A57",
  historicalSlate: "#6DA1C4",
  amber: "#FBBF24",
  danger: "#F87171",
  dangerSoft: "rgba(248, 113, 113, 0.16)",
  ivory: "#FAF9F5",

  // Editorial tokens harmonized with Boletaria web
  ivorySoft: "#F3F0E8",
  ink: "#191918",
  inkSoft: "#4A4843",
  cardElevated: "#1D2522",
  radius: {
    xs: 6,
    sm: 10,
    md: 14,
    lg: 18,
    xl: 24,
    pill: 999,
  },
};

export const LIGHT_THEME = {
  // Boletaria Web Editorial Light Palette (used by Recolector+, Calendario, Mis zonas, Cuenta & Tab Bar)
  bg: "#F6F3EC",
  panel: "#FFFFFF",
  panelSoft: "#EFECE3",
  panelHeader: "#FAF8F3",
  cardElevated: "#FFFFFF",
  border: "#E2DDD1",
  borderStrong: "#CFC8B8",

  text: "#1A241E",
  textSoft: "#3E4A42",
  muted: "#6B776F",

  moss: "#3B5B46",
  mossDark: "#2C4635",
  accent: "#3B5B46",
  accentBright: "#2C4635",
  accentSoft: "rgba(59, 91, 70, 0.10)",
  accentBorder: "rgba(59, 91, 70, 0.30)",

  pink: "#DB2777",
  pinkBright: "#BE185D",
  pinkSoft: "rgba(219, 39, 119, 0.09)",
  pinkBorder: "rgba(219, 39, 119, 0.32)",

  chestnut: "#8B5A33",
  chestnutBright: "#704624",
  chestnutSoft: "rgba(139, 90, 51, 0.10)",
  terracotta: "#C96442",
  historicalSlate: "#3C6E8F",
  amber: "#B45309",
  amberSoft: "rgba(217, 119, 6, 0.10)",
  amberBorder: "rgba(217, 119, 6, 0.30)",
  danger: "#C81E1E",
  dangerSoft: "rgba(220, 38, 38, 0.09)",
  dangerBorder: "rgba(220, 38, 38, 0.28)",

  ivory: "#FAF9F5",
  onAccent: "#FAF9F5",
  radius: THEME.radius,
};

export type ThemeTokens = typeof LIGHT_THEME;
