// Keep preferences and the short-lived session working if browser storage is disabled.
const temporary = new Map<string, string>()
export function preference(name: string, value?: string, session = false): string | null {
  const key = 'krikbuzz.' + name
  if (value !== undefined) temporary.set(key, value)
  try {
    const storage = session ? window.sessionStorage : window.localStorage
    if (value === undefined) return temporary.get(key) ?? storage.getItem(key)
    if (value) storage.setItem(key, value)
    else storage.removeItem(key)
  } catch {
    // Private browsing can deny access to both storage objects.
  }
  return temporary.get(key) ?? null
}
