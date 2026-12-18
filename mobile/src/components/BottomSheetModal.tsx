import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
 * Native bottom sheet modal whose shaded backdrop stays fixed in place
 * while only the sheet glides smoothly up/down.
 * Swiping down animates continuously from the live finger position with zero jump,
 * matching the exact same dismiss motion as tapping X.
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
  const translateY = useRef(new Animated.Value(visible ? 0 : SCREEN_H * 0.65)).current;
  const dismissingRef = useRef<boolean>(false);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const animateOut = useCallback(
    (notifyParent: boolean) => {
      if (dismissingRef.current) return;
      dismissingRef.current = true;
      Animated.parallel([
        Animated.timing(backdropOpacity, {
          toValue: 0,
          duration: 185,
          easing: Easing.out(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.timing(translateY, {
          toValue: SCREEN_H * 0.72,
          duration: 200,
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
      setMounted(true);
      backdropOpacity.setValue(1);
      translateY.setValue(SCREEN_H * 0.5);
      Animated.spring(translateY, {
        toValue: 0,
        damping: 26,
        stiffness: 245,
        mass: 0.9,
        useNativeDriver: true,
      }).start();
    } else if (mounted && !dismissingRef.current) {
      animateOut(false);
    }
  }, [visible, mounted, backdropOpacity, translateY, animateOut]);

  const panResponder = useMemo(
    () =>
      PanResponder.create({
        onStartShouldSetPanResponder: () => false,
        onMoveShouldSetPanResponder: (_evt, g) =>
          enableSwipeDown && g.dy > 5 && Math.abs(g.dy) > Math.abs(g.dx) * 0.75,
        onMoveShouldSetPanResponderCapture: (_evt, g) =>
          enableSwipeDown && g.dy > 6 && Math.abs(g.dy) > Math.abs(g.dx) * 0.9,
        onPanResponderMove: (_evt, g) => {
          if (g.dy > 0) {
            translateY.setValue(g.dy);
            const nextAlpha = Math.max(0.25, 1 - g.dy / (SCREEN_H * 0.65));
            backdropOpacity.setValue(nextAlpha);
          } else {
            translateY.setValue(g.dy * 0.14);
          }
        },
        onPanResponderRelease: (_evt, g) => {
          if (g.dy > 56 || g.vy > 0.55) {
            animateOut(true);
          } else {
            Animated.parallel([
              Animated.spring(translateY, {
                toValue: 0,
                damping: 25,
                stiffness: 270,
                useNativeDriver: true,
              }),
              Animated.timing(backdropOpacity, {
                toValue: 1,
                duration: 140,
                useNativeDriver: true,
              }),
            ]).start();
          }
        },
        onPanResponderTerminate: () => {
          Animated.parallel([
            Animated.spring(translateY, {
              toValue: 0,
              damping: 25,
              stiffness: 270,
              useNativeDriver: true,
            }),
            Animated.timing(backdropOpacity, {
              toValue: 1,
              duration: 140,
              useNativeDriver: true,
            }),
          ]).start();
        },
      }),
    [enableSwipeDown, translateY, backdropOpacity, animateOut]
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
        <Pressable style={StyleSheet.absoluteFill} onPress={() => animateOut(true)} />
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
      onRequestClose={() => animateOut(true)}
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
