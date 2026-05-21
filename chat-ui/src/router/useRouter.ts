import { useEffect, useState } from 'react'

interface RouterState {
  path: string
  query: URLSearchParams
}

interface Router extends RouterState {
  navigate: (path: string) => void
}

function parsePath(): RouterState {
  return {
    path: window.location.pathname || '/',
    query: new URLSearchParams(window.location.search),
  }
}

export function useRouter(): Router {
  const [state, setState] = useState<RouterState>(parsePath)

  useEffect(() => {
    const handlePop = () => setState(parsePath())
    window.addEventListener('popstate', handlePop)
    return () => window.removeEventListener('popstate', handlePop)
  }, [])

  const navigate = (path: string) => {
    window.history.pushState(null, '', path)
    setState(parsePath())
  }

  return { ...state, navigate }
}
