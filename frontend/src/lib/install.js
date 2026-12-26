import { useEffect, useState } from "react";

// Chrome and Edge offer the install once, often before React has started, so keep the offer here.
let offer = null;
const listeners = new Set();
const tell = () => listeners.forEach((listener) => listener(offer));

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  offer = event;
  tell();
});
window.addEventListener("appinstalled", () => {
  offer = null;
  tell();
});

const isInstalled = window.matchMedia("(display-mode: standalone)").matches;
const isMacSafari =
  /Macintosh/.test(navigator.userAgent) &&
  /Version\/.*Safari/.test(navigator.userAgent) &&
  navigator.maxTouchPoints === 0; // iPads also say Macintosh

/** `install` is null when this browser has no install window to show. */
export function useInstall() {
  const [ready, setReady] = useState(offer);

  useEffect(() => {
    listeners.add(setReady);
    setReady(offer);
    return () => listeners.delete(setReady);
  }, []);

  async function install() {
    ready.prompt();
    await ready.userChoice;
    offer = null; // each offer works once
    tell();
  }

  return { install: ready && install, showSafariSteps: isMacSafari && !isInstalled };
}
