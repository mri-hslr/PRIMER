export {}

declare global {
  interface Window {
    __introState?: "playing" | "done"
  }
}
