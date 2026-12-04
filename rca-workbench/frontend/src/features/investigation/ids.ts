export function newHumanId(): string {
  return `h_${globalThis.crypto.randomUUID().replaceAll('-', '')}`;
}
