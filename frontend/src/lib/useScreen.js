import { useEffect, useState } from "react";
import { flushSync } from "react-dom";

const SCREENS = ["play", "solo", "group", "join"];

function fromUrl() {
  const [screen] = window.location.hash.slice(1).split("/"); // an invite is join/CODE
  return SCREENS.includes(screen) ? screen : "home";
}

/** The screen before a game, kept in the URL so the browser's Back button works. */
export function useScreen() {
  const [screen, setScreen] = useState(fromUrl);

  useEffect(() => {
    function onHashChange() {
      const show = () => {
        flushSync(() => setScreen(fromUrl()));
        window.scrollTo(0, 0);
        document.querySelector("h1")?.focus({ preventScroll: true });
      };
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (document.startViewTransition && !still) document.startViewTransition(show);
      else show();
    }
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  function go(next) {
    window.location.hash = next === "home" ? "" : next;
  }

  /** Change what is behind a running game, without a transition or a history entry. */
  function replace(next) {
    window.history.replaceState(null, "", `#${next}`);
    setScreen(next);
  }

  return { screen, go, replace };
}
