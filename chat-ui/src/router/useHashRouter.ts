import { useEffect, useState } from 'react'

interface RouterState {
  path: string
  query: URLSearchParams
}

interface HashRouter extends RouterState {
  navigate: (path: string) => void
}

function parseHash(): RouterState {
  const hash = window.location.hash.replace(/^#/, '') || '/'
  const [path, queryStr] = hash.split('?')
  return {
    path: path || '/',
    query: new URLSearchParams(queryStr ?? ''),
  }
}

export function useHashRouter(): HashRouter {
  const [state, setState] = useState<RouterState>(parseHash)

  useEffect(() => {
    const handleHashChange = () => {
      setState(parseHash())
    }
    window.addEventListener('hashchange', handleHashChange)
    return () => {
      window.removeEventListener('hashchange', handleHashChange)
    }
  }, [])

  const navigate = (path: string) => {
    window.location.hash = path
  }

  return { ...state, navigate }
}
