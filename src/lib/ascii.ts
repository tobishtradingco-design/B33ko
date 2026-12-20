// Plain ASCII conversion for the Plain Text mode (G30).

export const PLAIN_TEXT_KEY = 'b33ko.plainText';

const MAP: Record<string, string> = {
  '\u2018': "'", '\u2019': "'", '\u201A': "'", '\u201B': "'", '\u2032': "'",
  '\u201C': '"', '\u201D': '"', '\u201E': '"', '\u201F': '"', '\u2033': '"', '\u00AB': '"', '\u00BB': '"',
  '\u2013': '-', '\u2014': '--', '\u2015': '--', '\u2212': '-', '\u2010': '-', '\u2011': '-',
  '\u2026': '...', '\u2022': '*', '\u00B7': '-', '\u2023': '*', '\u25CF': '*', '\u25E6': '*',
  '\u2192': '->', '\u2190': '<-', '\u2194': '<->', '\u21D2': '=>', '\u2191': '^', '\u2193': 'v',
  '\u00A0': ' ', '\u2009': ' ', '\u200A': ' ', '\u202F': ' ', '\u2002': ' ', '\u2003': ' ',
  '\u00D7': 'x', '\u00F7': '/', '\u2264': '<=', '\u2265': '>=', '\u2260': '!=', '\u2248': '~',
  '\u00A9': '(c)', '\u00AE': '(R)', '\u2122': '(TM)', '\u00B0': ' deg', '\u20AC': 'EUR', '\u00A3': 'GBP',
  '\u2713': 'v', '\u2714': 'v', '\u2715': 'x', '\u2716': 'x', '\u2717': 'x', '\u00DF': 'ss', '\u00C6': 'AE', '\u00E6': 'ae',
};

/** Convert any string to printable ASCII: smart punctuation mapped, accents stripped, emoji and other symbols dropped. */
export function toAscii(input: string | null | undefined): string {
  if (!input) return '';
  let out = '';
  for (const ch of input) out += MAP[ch] ?? ch;
  out = out.normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
  // keep tab/newline and printable ASCII; drop everything else (emoji, variation selectors, CJK, symbols)
  out = out.replace(/[^\t\n\r\x20-\x7E]/g, '');
  return out.replace(/ {2,}/g, ' ');
}
