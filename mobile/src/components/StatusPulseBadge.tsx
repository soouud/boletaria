import React, { useEffect, useRef } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import { THEME } from "../theme";

export interface StatusPulseBadgeProps {
  connected: boolean;
  label?: string;
}

const EMERALD_DOT = "#34D399";
const EMERALD_RING = "rgba(52, 211, 153, 0.45)";
const OFFLINE_RING = "rgba(248, 113, 113, 0.24)";

export function StatusPulseBadge({ connected, label }: StatusPulseBadgeProps) {
  const pulse = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (!connected) {
      pulse.stopAnimation();
      pulse.setValue(0);
      return;
    }

    const animation = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, {
          toValue: 1,
          duration: 1200,
          easing: Easing.inOut(Easing.ease),
          useNativeDriver: true,
        }),
        Animated.timing(pulse, {
          toValue: 0,
          duration: 1200,
          easing: Easing.inOut(Easing.ease),
          useNativeDriver: true,
        }),
      ])
    );

    animation.start();
    return () => {
      animation.stop();
    };
  }, [connected, pulse]);

  const dotScale = pulse.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 0.9],
  });

  const dotOpacity = pulse.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 0.64],
  });

  const haloScale = pulse.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 2.05],
  });

  const haloOpacity = pulse.interpolate({
    inputRange: [0, 1],
    outputRange: [0.55, 0],
  });

  const resolvedLabel = label ?? (connected ? "Estado: Activo" : "Estado: Desconectado");

  return (
    <View
      style={[
        styles.badge,
        connected ? styles.badgeConnected : styles.badgeDisconnected,
      ]}
      accessible
      accessibilityRole="text"
      accessibilityLabel={resolvedLabel}
    >
      <View style={styles.dotSlot}>
        {connected ? (
          <>
            <Animated.View
              style={[
                styles.halo,
                {
                  backgroundColor: EMERALD_RING,
                  opacity: haloOpacity,
                  transform: [{ scale: haloScale }],
                },
              ]}
            />
            <Animated.View
              style={[
                styles.dot,
                {
                  backgroundColor: EMERALD_DOT,
                  opacity: dotOpacity,
                  transform: [{ scale: dotScale }],
                },
              ]}
            />
          </>
        ) : (
          <>
            <View style={[styles.offlineHalo, { backgroundColor: OFFLINE_RING }]} />
            <View style={[styles.dot, { backgroundColor: THEME.danger }]} />
          </>
        )}
      </View>

      <Text
        style={[
          styles.label,
          { color: connected ? THEME.accentBright : THEME.danger },
        ]}
        numberOfLines={1}
      >
        {resolvedLabel}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    flexDirection: "row",
    alignItems: "center",
    alignSelf: "flex-start",
    gap: 8,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: THEME.radius.pill,
    borderWidth: 1,
  },
  badgeConnected: {
    backgroundColor: THEME.accentSoft,
    borderColor: THEME.accentBorder,
  },
  badgeDisconnected: {
    backgroundColor: THEME.dangerSoft,
    borderColor: "rgba(248, 113, 113, 0.36)",
  },
  dotSlot: {
    width: 12,
    height: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  halo: {
    position: "absolute",
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  offlineHalo: {
    position: "absolute",
    width: 12,
    height: 12,
    borderRadius: 6,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  label: {
    fontSize: 11.5,
    fontWeight: "600",
    letterSpacing: 0.15,
  },
});
