const SESSION_KEY = 'arbiter_startup_played'

function prefersReducedMotion(): boolean {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export interface UseStartupAnimationResult {
  shouldPlay: boolean
  onComplete: () => void
}

export function useStartupAnimation(): UseStartupAnimationResult {
  const alreadyPlayed = sessionStorage.getItem(SESSION_KEY) === 'true'
  const reducedMotion = prefersReducedMotion()

  const shouldPlay = !alreadyPlayed && !reducedMotion

  function onComplete() {
    sessionStorage.setItem(SESSION_KEY, 'true')
  }

  return { shouldPlay, onComplete }
}
