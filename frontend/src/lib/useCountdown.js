import { useEffect, useState } from "react";

/** Whole seconds until startsAt: 3, 2, 1, then 0. Null while there is nothing to count down to. */
export function useCountdown(startsAt) {
  const [tick, setTick] = useState(0);
  const left = startsAt ? Math.max(0, startsAt - Date.now()) : 0;

  useEffect(() => {
    if (!left) return undefined;
    const timer = setTimeout(() => setTick((t) => t + 1), (left % 1000) + 5); // when the number changes
    return () => clearTimeout(timer);
  }, [startsAt, tick]);

  return startsAt == null ? null : Math.ceil(left / 1000);
}
