import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Animated,
  Dimensions,
  Easing,
  Keyboard,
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
import * as Haptics from "../utils/haptics";

interface BottomSheetModalProps {
  visible: boolean;
  onClose: () => void;
  children: React.ReactNode;
  /** Optional header rendered inside the dedicated top drag zone (handle + title bar) */
  header?: React.ReactNode;
  sheetStyle?: StyleProp<ViewStyle>;
  backdropColor?: string;
  avoidKeyboard?: boolean;
  enableSwipeDown?: boolean;
  /** Optional flag indicating whether an inner ScrollView is currently scrolled to top (y <= 2) */
  scrollAtTop?: boolean;
  handleColor?: string;
  showHandle?: boolean;
}

const SCREEN_H = Dimensions.get("window").height;
const DISMISS_THRESHOLD = 52;

/**
 * Fluid native bottom sheet modal:
 * - Static dim backdrop (never slides up with the sheet)
 * - Live finger tracking + velocity-aware glide down with subtle haptic feedback
 * - Supports dragging from the handle, header, or sheet body (when scrolled to top)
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
  scrollAtTop = true,
  handleColor = "rgba(107, 119, 111, 0.35)",
  showHandle = true,
}: BottomSheetModalProps) {
  const [mounted, setMounted] = useState(visible);
  const backdropOpacity = useRef(new Animated.Value(visible ? 1 : 0)).current;
  const translateY = useRef(new Animated.Value(visible ? 0 : SCREEN_H * 0.65)).current;
  const dismissingRef = useRef<boolean>(false);
  const crossedThresholdRef = useRef<boolean>(false);
  const scrollAtTopRef = useRef<boolean>(scrollAtTop);
  scrollAtTopRef.current = scrollAtTop;
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const animateOut = useCallback(
    (notifyParent: boolean, velocityY = 0, playHaptic = true) => {
      if (dismissingRef.current) return;
      dismissingRef.current = true;
      Keyboard.dismiss();
      if (playHaptic) {
        Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
      }
      const fastDuration = Math.max(125, Math.min(200, Math.round(195 - Math.abs(velocityY) * 45)));
      Animated.parallel([
        Animated.timing(backdropOpacity, {
          toValue: 0,
          duration: fastDuration,
          easing: Easing.out(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.timing(translateY, {
          toValue: SCREEN_H * 0.78,
          duration: fastDuration,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }),
      ]).start(() => {
        dismissingRef.current = false;
        setMounted(false);
        if (notifyParent) {
          onCloseRef.current();
        }
      });
    },
    [backdropOpacity, translateY]
  );

  useEffect(() => {
    if (visible) {
      dismissingRef.current = false;
      crossedThresholdRef.current = false;
      setMounted(true);
      backdropOpacity.setValue(1);
      translateY.setValue(SCREEN_H * 0.45);
      Animated.spring(translateY, {
        toValue: 0,
        damping: 26,
        stiffness: 260,
        mass: 0.85,
        useNativeDriver: true,
      }).start();
    } else if (mounted && !dismissingRef.current) {
      animateOut(false, 0, false);
    }
  }, [visible, mounted, backdropOpacity, translateY, animateOut]);

  const snapBack = useCallback(() => {
    crossedThresholdRef.current = false;
    Animated.parallel([
      Animated.spring(translateY, {
        toValue: 0,
        damping: 24,
        stiffness: 280,
        mass: 0.85,
        useNativeDriver: true,
      }),
      Animated.timing(backdropOpacity, {
        toValue: 1,
        duration: 130,
        useNativeDriver: true,
      }),
    ]).start();
  }, [translateY, backdropOpacity]);

  const handleDragMove = useCallback(
    (dy: number) => {
      if (dy > 0) {
        translateY.setValue(dy);
        const nextAlpha = Math.max(0.2, 1 - dy / (SCREEN_H * 0.58));
        backdropOpacity.setValue(nextAlpha);
        if (dy >= DISMISS_THRESHOLD && !crossedThresholdRef.current) {
          crossedThresholdRef.current = true;
          Haptics.selectionAsync().catch(() => {});
        } else if (dy < DISMISS_THRESHOLD - 12 && crossedThresholdRef.current) {
          crossedThresholdRef.current = false;
        }
      } else {
        translateY.setValue(dy * 0.12);
      }
    },
    [translateY, backdropOpacity]
  );

  // High-priority drag responder on handle + header bar
  const headerPanResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => false,
        onMoveShouldSetPanResponder: (_evt, g) =>
          enableSwipeDown && g.dy > 4 && Math.abs(g.dy) > Math.abs(g.dx) * 0.7,
        onMoveShouldSetPanResponderCapture: (_evt, g) =>
          enableSwipeDown && g.dy > 5 && Math.abs(g.dy) > Math.abs(g.dx) * 0.85,
        onPanResponderMove: (_evt, g) => handleDragMove(g.dy),
        onPanResponderRelease: (_evt, g) => {
          if (g.dy >= DISMISS_THRESHOLD || g.vy > 0.5) {
            animateOut(true, g.vy, !crossedThresholdRef.current);
          } else {
            snapBack();
          }
        },
        onPanResponderTerminate: snapBack,
      }),
    [enableSwipeDown, handleDragMove, animateOut, snapBack]
  );

  // Secondary sheet-body drag responder (activates smoothly when pulling down from top of scroll)
  const bodyPanResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => false,
        onMoveShouldSetPanResponder: (_evt, g) =>
          enableSwipeDown &&
          scrollAtTopRef.current &&
          g.dy > 10 &&
          Math.abs(g.dy) > Math.abs(g.dx) * 1.15,
        onPanResponderMove: (_evt, g) => handleDragMove(g.dy),
        onPanResponderRelease: (_evt, g) => {
          if (g.dy >= DISMISS_THRESHOLD || g.vy > 0.55) {
            animateOut(true, g.vy, !crossedThresholdRef.current);
          } else {
            snapBack();
          }
        },
        onPanResponderTerminate: snapBack,
      }),
    [enableSwipeDown, handleDragMove, animateOut, snapBack]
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
        <Pressable style={StyleSheet.absoluteFill} onPress={() => animateOut(true, 0, true)} />
      </Animated.View>

      {/* Sliding sheet */}
      <Animated.View
        style={[
          styles.sheetBase,
          sheetStyle,
          { transform: [{ translateY }] },
        ]}
        {...bodyPanResponder.panHandlers}
      >
        {/* Full top drag zone covers both the pill handle and the header bar */}
        <View style={styles.dragHeaderWrap} {...headerPanResponder.panHandlers}>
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
      statusBarTranslucent={Platform.OS === "android"}
      onRequestClose={() => animateOut(true, 0, true)}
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
    paddingTop: 9,
    paddingBottom: 10,
    alignItems: "center",
  },
  handleBar: {
    width: 42,
    height: 4.5,
    borderRadius: 999,
  },
});
