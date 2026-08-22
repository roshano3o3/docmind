// Shared motion primitives -- precise and mechanical, never bouncy.
// No spring physics anywhere; every transition is a fixed-duration tween.

export const EASE_MECHANICAL: [number, number, number, number] = [0.65, 0, 0.35, 1];

export const TRANSITION_FAST = { duration: 0.18, ease: EASE_MECHANICAL };
export const TRANSITION = { duration: 0.32, ease: EASE_MECHANICAL };
export const TRANSITION_SLOW = { duration: 0.6, ease: EASE_MECHANICAL };

export const fadeUp = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0 },
};

export const fadeIn = {
  hidden: { opacity: 0 },
  show: { opacity: 1 },
};

export function staggerContainer(stagger = 0.06, delayChildren = 0) {
  return {
    hidden: {},
    show: {
      transition: { staggerChildren: stagger, delayChildren },
    },
  };
}
