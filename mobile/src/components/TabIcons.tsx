import React from "react";
import Svg, { Path } from "react-native-svg";

interface BoletusTabIconProps {
  size?: number;
  color: string;
  filled?: boolean;
}

/**
 * Minimalist editorial Boletus mushroom silhouette for the Recolector+ tab icon.
 */
export function BoletusTabIcon({
  size = 21,
  color,
  filled = false,
}: BoletusTabIconProps) {
  if (filled) {
    return (
      <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
        {/* Cap */}
        <Path
          d="M3.2 12.2C3.2 7.2 7.1 3.6 12 3.6C16.9 3.6 20.8 7.2 20.8 12.2C20.8 13.4 19.8 14.2 18.4 14.2H5.6C4.2 14.2 3.2 13.4 3.2 12.2Z"
          fill={color}
        />
        {/* Stem */}
        <Path
          d="M8.9 14.2H15.1L15.7 17.8C16 19.6 14.6 21 12.8 21H11.2C9.4 21 8 19.6 8.3 17.8L8.9 14.2Z"
          fill={color}
          opacity={0.78}
        />
        {/* Subtle gill divider */}
        <Path
          d="M6.4 13.6C8.6 12.9 15.4 12.9 17.6 13.6"
          stroke="#FAF8F3"
          strokeWidth={1.2}
          strokeLinecap="round"
        />
      </Svg>
    );
  }

  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      {/* Cap outline */}
      <Path
        d="M3.5 12.1C3.5 7.4 7.3 3.9 12 3.9C16.7 3.9 20.5 7.4 20.5 12.1C20.5 13.2 19.6 14 18.3 14H5.7C4.4 14 3.5 13.2 3.5 12.1Z"
        stroke={color}
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Stem outline */}
      <Path
        d="M9.1 14L8.5 17.7C8.2 19.4 9.5 20.8 11.2 20.8H12.8C14.5 20.8 15.8 19.4 15.5 17.7L14.9 14"
        stroke={color}
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Subtle gill curve */}
      <Path
        d="M6.6 12.3C8.8 11.7 15.2 11.7 17.4 12.3"
        stroke={color}
        strokeWidth={1.25}
        strokeLinecap="round"
        opacity={0.75}
      />
    </Svg>
  );
}
