import { useEffect, useState } from 'react'
import type { ServerStatus } from '../lib/api'

const DEFAULT: ServerStatus = {
  online: false,
  playerCount: 0,
  maxPlayers: 0,
  players: [],
  map: '—',
  mapName: '—',
  serverName: 'BeamMP Server',
}

export function useServerStatus(instanceId: string) {
  const [status, setStatus] = useState<ServerStatus>(DEFAULT)

  useEffect(() => {
    // Au premier rendu, aucun serveur n'est encore choisi : ouvrir le flux donnerait
    // « /api/i//stream », un 404 à chaque chargement du tableau de bord.
    if (!instanceId) return
    const es = new EventSource(`/api/i/${instanceId}/stream`)
    es.onmessage = (e) => {
      try { setStatus(JSON.parse(e.data) as ServerStatus) } catch { /* noop */ }
    }
    es.onerror = () => setStatus((s) => ({ ...s, online: false }))
    return () => es.close()
  }, [instanceId])

  return status
}
