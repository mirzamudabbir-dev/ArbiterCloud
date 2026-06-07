import { useState } from 'react'
import { RouterProvider } from 'react-router-dom'
import { router } from '@/routes'
import StartupAnimation from '@/components/startup/StartupAnimation'
import { useStartupAnimation } from '@/components/startup/useStartupAnimation'

export default function App() {
  const { shouldPlay, onComplete } = useStartupAnimation()
  const [animationDone, setAnimationDone] = useState(!shouldPlay)

  function handleComplete() {
    onComplete()
    setAnimationDone(true)
  }

  if (!animationDone) {
    return <StartupAnimation onComplete={handleComplete} />
  }

  return <RouterProvider router={router} />
}
