// Whether this phone plays friends' singing. People in the same room have already heard it.
const KEY = "antakshri-replays";

export function replaysOn() {
  try {
    return localStorage.getItem(KEY) !== "off";
  } catch {
    return true;
  }
}

export function saveReplays(on) {
  try {
    localStorage.setItem(KEY, on ? "on" : "off");
  } catch {
    // Storage is blocked, so the choice lasts until the page closes.
  }
}
