// Plain ASCII helpers kept from the original scaffold.
export const ASCII_CHUNK = 4000;

export function sanitizeAscii(input: string): string {
  let out = "";
  for (const ch of input.replace(/\*+/g, "")) {
    const code = ch.charCodeAt(0);
    out += (code >= 32 && code < 127) || ch === "\n" || ch === "\t" ? ch : "?";
  }
  return out;
}

export function splitAscii(text: string, size = ASCII_CHUNK): string[] {
  const clean = sanitizeAscii(text);
  const parts: string[] = [];
  for (let i = 0; i < Math.max(clean.length, 1); i += size) parts.push(clean.slice(i, i + size));
  return parts;
}

export class LongReadBuffer {
  private parts: string[] = [];
  push(chunk: string): void {
    this.parts.push(chunk);
  }
  take(maxChars: number): { text: string; cut: string } {
    const full = this.parts.join("");
    this.parts = [];
    if (full.length <= maxChars) return { text: full, cut: "none" };
    return { text: full.slice(0, maxChars), cut: `explicit: kept ${maxChars} of ${full.length} chars` };
  }
}
