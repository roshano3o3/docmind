import { useEffect, useState } from "react";

/** Animates a number from 0 to `target` over `duration` ms using rAF. */
export function useCountUp(target: number | null, duration = 900, disabled = false): number | null {
  const [value, setValue] = useState<number | null>(disabled ? target : 0);

  useEffect(() => {
    if (target === null) {
      setValue(null);
      return;
    }
    if (disabled) {
      setValue(target);
      return;
    }

    const targetValue = target;
    let frame: number;
    const start = performance.now();

    function tick(now: number) {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      setValue(targetValue * progress);
      if (progress < 1) {
        frame = requestAnimationFrame(tick);
      }
    }

    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, duration, disabled]);

  return value;
}
