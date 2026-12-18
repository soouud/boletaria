import { createAudioPlayer, setAudioModeAsync } from "expo-audio";

const SETAL_SOUND = require("../../assets/sounds/setal_saved.wav");
const ZONE_SOUND = require("../../assets/sounds/zone_created.wav");

let audioConfigured = false;

async function ensureAudioMode(): Promise<void> {
  if (audioConfigured) return;
  audioConfigured = true;
  try {
    // Respect hardware ringer/silent switch (plays only when ringer is active)
    await setAudioModeAsync({
      playsInSilentMode: false,
      shouldPlayInBackground: false,
    });
  } catch {
    // Ignore if audio mode cannot be set on simulator/device
  }
}

async function playAsset(source: number): Promise<void> {
  try {
    await ensureAudioMode();
    const player = createAudioPlayer(source);
    player.volume = 0.65;
    player.play();
    setTimeout(() => {
      try {
        player.remove();
      } catch {
        // Ignore cleanup errors
      }
    }, 1200);
  } catch {
    // Never interrupt UX if audio playback is unavailable
  }
}

export function playSetalSavedSound(): void {
  void playAsset(SETAL_SOUND);
}

export function playZoneCreatedSound(): void {
  void playAsset(ZONE_SOUND);
}
