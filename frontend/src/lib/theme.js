// Light unless the player picks dark. index.html applies a saved choice before the page is drawn.
const KEY = "antakshri-theme";
const root = document.documentElement;
// The phone's status bar. Same colours as index.html, and --page in index.css.
const BAR = { light: "#d3125a", dark: "#180812" };

export const isDark = () => root.dataset.theme === "dark";

function setDark(dark) {
  if (dark) root.dataset.theme = "dark";
  else delete root.dataset.theme;
  document.querySelector('meta[name="theme-color"]').content = dark ? BAR.dark : BAR.light;
  try {
    localStorage.setItem(KEY, dark ? "dark" : "light");
  } catch {
    // Storage is blocked, so the choice lasts until the page closes.
  }
}

// The spread animates a picture of the page. On iPhones that picture stops above Safari's toolbar, so
// what shows through the toolbar would vanish until the end. There, index.css fades the colours instead.
const IPHONE = window.CSS?.supports("-webkit-touch-callout", "none");

/** Switch theme, spreading the new one down the page. `render` must redraw at once, not later. */
export function switchTheme(dark, render) {
  if ("spread" in root.dataset) return; // still switching
  const apply = () => {
    setDark(dark);
    render();
  };
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || still || IPHONE) {
    apply();
    return;
  }

  root.dataset.spread = ""; // index.css animates the switch while this is here
  const { ready, finished } = document.startViewTransition(apply);
  ready.catch(() => {}); // cut short by changing screen, which is fine
  finished.finally(() => delete root.dataset.spread);
}
