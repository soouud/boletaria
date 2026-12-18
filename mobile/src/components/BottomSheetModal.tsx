import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Animated,
  Dimensions,
  Easing,
  KeyboardAvoidingView,
  Modal,
  PanResponder,
  Platform,
  Pressable,
  StyleProp,
  StyleSheet,
  View,
  ViewStyle,
} from "react-native";

interface BottomSheetModalProps {
  visible: boolean;
  onClose: () => void;
  children: React.ReactNode;
  /** Optional header rendered inside the swipe-down drag zone (handle + title bar) */
  header?: React.ReactNode;
  sheetStyle?: StyleProp<ViewStyle>;
  backdropColor?: string;
  avoidKeyboard?: boolean;
  enableSwipeDown?: boolean;
  handleColor?: string;
  showHandle?: boolean;
}

const SCREEN_H = Dimensions.get("window").height;

/**
 * Native bottom sheet modal whose shaded backdrop appears statically in place
 * while only the sheet content slides smoothly up/down.
 * Swiping down from the handle or header uses the exact same dismiss animation as tapping X.
 */
export function BottomSheetModal({
  visible,
  onClose,
  children,
  header,
  sheetStyle,
  backdropColor = "rgba(18, 24, 20, 0.46)",
  avoidKeyboard = false,
  enableSwipeDown = true,
  handleColor = "rgba(107, 119, 111, 0.35)",
  showHandle = true,
}: BottomSheetModalProps) {
  const [mounted, setMounted] = useState(visible);
  const backdropOpacity = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const translateY = useRef(new Animated.Value(visible ? 0 : SCREEN_H * 0.6)).current;
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (visible) {
      setMounted(true);
      backdropOpacity.setValue(1);
      translateY.setValue(SCREEN_H * 0.48);
      Animated.spring(translateY, {
        toValue: 0,
        damping: 26,
        stiffness: 250,
        mass: 0.9,
        useNativeDriver: true,
      }).start();
    } else if (mounted) {
      Animated.parallel([
        Animated.timing(backdropOpacity, {
          toValue: 0,
          duration: 185,
          easing: Easing.out(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.timing(translateY, {
          toValue: SCREEN_H * 0.62,
          duration: 210,
          easing: Easing.in(Easing.cubic),
          useNativeDriver: true,
        }),
      ]).start(({ finished }) => {
        if (finished) setMounted(false);
      });
    }
  }, [visible, mounted, backdropOpacity, translateY]);

  const panResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => false,
        onMoveShouldSetPanResponder: (_evt, g) =>
          enableSwipeDown && g.dy > 6 && Math.abs(g.dy) > Math.abs(g.dx) * 0.8,
        onPanResponderMove: (_evt, g) => {
          if (g.dy > 0) {
            translateY.setValue(g.dy);
          } else {
            // Subtle rubber-band resistance upward
            translateY.setValue(g.dy * 0.14);
          }
        },
        onPanResponderRelease: (_evt, g) => {
          if (g.dy > 62 || g.vy > 0.65) {
            // Trigger parent onClose so the exact same unified dismiss animation runs
            onCloseRef.current();
          } else {
            Animated.spring(translateY, {
              toValue: 0,
              damping: 24,
              stiffness: 260,
              useNativeDriver: true,
            }).start();
          }
        },
        onPanResponderTerminate: () => {
          Animated.spring(translateY, {
            toValue: 0,
            damping: 24,
            stiffness: 260,
            useNativeDriver: true,
          }).start();
        },
      }),
    [enableSwipeDown, translateY]
  );

  if (!mounted) return null;

  const content = (
    <View style={styles.root} pointerEvents="box-none">
      {/* Static shaded backdrop — never slides vertically */}
      <Animated.View
        style={[
          StyleSheet.absoluteFill,
          { backgroundColor: backdropColor, opacity: backdropOpacity },
        ]}
      >
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} />
      </Animated.View>

      {/* Sliding sheet */}
      <Animated.View
        style={[
          styles.sheetBase,
          sheetStyle,
          { transform: [{ translateY }] },
        ]}
      >
        {/* Full top drag zone covers both the pill handle and the header bar */}
        <View style={styles.dragHeaderWrap} {...panResponder.panHandlers}>
          {showHandle ? (
            <View style={styles.handleZone}>
              <View style={[styles.handleBar, { backgroundColor: handleColor }]} />
            </View>
          ) : null}
          {header}
        </View>
        {children}
      </Animated.View>
    </View>
  );

  return (
    <Modal
      visible={mounted}
      transparent
      animationType="none"
      statusBarTranslucent
      onRequestClose={onClose}
    >
      {avoidKeyboard ? (
        <KeyboardAvoidingView
          style={styles.flex}
          behavior={Platform.OS === "ios" ? "padding" : "height"}
        >
          {content}
        </KeyboardAvoidingView>
      ) : (
        content
      )}
    </Modal>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  root: {
    flex: 1,
    justifyContent: "flex-end",
  },
  sheetBase: {
    width: "100%",
    overflow: "hidden",
  },
  dragHeaderWrap: {
    width: "100%",
  },
  handleZone: {
    width: "100%",
    paddingTop: 8,
    paddingBottom: 10,
    alignItems: "center",
  },
  handleBar: {
    width: 40,
    height: 4.5,
    borderRadius: 999,
  },
});
