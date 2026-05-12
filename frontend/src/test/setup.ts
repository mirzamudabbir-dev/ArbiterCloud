import '@testing-library/jest-dom'

// jsdom in some vitest versions ships with a broken localStorage (--localstorage-file warning).
// Replace it with a plain in-memory implementation so all tests can rely on the full Storage API.
const buildLocalStorageMock = () => {
  let store: Record<string, string> = {}
  return {
    getItem: (key: string): string | null => store[key] ?? null,
    setItem: (key: string, value: string): void => { store[key] = String(value) },
    removeItem: (key: string): void => { delete store[key] },
    clear: (): void => { store = {} },
    key: (index: number): string | null => Object.keys(store)[index] ?? null,
    get length() { return Object.keys(store).length },
  }
}

Object.defineProperty(window, 'localStorage', { value: buildLocalStorageMock(), writable: true })

// Recharts' ResponsiveContainer uses ResizeObserver which jsdom does not implement.
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
window.ResizeObserver = ResizeObserverMock
