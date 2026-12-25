// Use the same origin for Vite's development proxy and the production server.
export function openSocket(since: number) {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return new WebSocket(protocol + '//' + location.host + '/ws?matchId=demo&since=' + since)
}
