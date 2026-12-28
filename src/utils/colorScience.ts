export interface RgbColor {
  r: number;
  g: number;
  b: number;
}

export interface LabColor {
  L: number;
  a: number;
  b: number;
}

// CIE D65 2-degree standard illuminant reference white
const D65_XN = 0.95047;
const D65_YN = 1.0;
const D65_ZN = 1.08883;

// CIE Lab constants (exact rational definitions)
const LAB_EPSILON = 216 / 24389; // ~0.008856
const LAB_KAPPA = 24389 / 27; // ~903.3

const POW_25_7 = 6103515625; // 25^7
const RAD_TO_DEG = 180 / Math.PI;
const DEG_TO_RAD = Math.PI / 180;

export function isValidHex(hex: string): boolean {
  return /^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$/.test(hex.trim());
}

export function normalizeHex(hex: string): string {
  const cleaned = hex.trim();
  if (!isValidHex(cleaned)) return '#000000';
  if (cleaned.length === 4) {
    const r = cleaned[1];
    const g = cleaned[2];
    const b = cleaned[3];
    return `#${r}${r}${g}${g}${b}${b}`.toUpperCase();
  }
  return cleaned.toUpperCase();
}

export function hexToRgb(hex: string): RgbColor {
  const normalized = normalizeHex(hex).slice(1);
  const intVal = parseInt(normalized, 16);
  return {
    r: (intVal >> 16) & 255,
    g: (intVal >> 8) & 255,
    b: intVal & 255,
  };
}

function srgbChannelToLinear(value: number): number {
  const s = value / 255;
  return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

/**
 * Converts sRGB (0..255) to CIE Lab (D65 2° standard illuminant).
 */
export function rgbToLab(r: number, g: number, b: number): LabColor {
  const rl = srgbChannelToLinear(r);
  const gl = srgbChannelToLinear(g);
  const bl = srgbChannelToLinear(b);

  // sRGB D65 to CIE XYZ matrix
  const x = rl * 0.4124564 + gl * 0.3575761 + bl * 0.1804375;
  const y = rl * 0.2126729 + gl * 0.7151522 + bl * 0.072175;
  const z = rl * 0.0193339 + gl * 0.119192 + bl * 0.9503041;

  const xr = x / D65_XN;
  const yr = y / D65_YN;
  const zr = z / D65_ZN;

  const f = (t: number) =>
    t > LAB_EPSILON ? Math.cbrt(t) : (LAB_KAPPA * t + 16) / 116;

  const fx = f(xr);
  const fy = f(yr);
  const fz = f(zr);

  return {
    L: 116 * fy - 16,
    a: 500 * (fx - fy),
    b: 200 * (fy - fz),
  };
}

export function hexToLab(hex: string): LabColor {
  const { r, g, b } = hexToRgb(hex);
  return rgbToLab(r, g, b);
}

function atan2Deg(y: number, x: number): number {
  const deg = Math.atan2(y, x) * RAD_TO_DEG;
  return deg >= 0 ? deg : deg + 360;
}

/**
 * Exact CIEDE2000 color difference (kL = kC = kH = 1) per
 * Sharma, Wu, and Dalal (2005), "The CIEDE2000 Color-Difference Formula:
 * Implementation Notes, Supplementary Test Data, and Mathematical Observations".
 */
export function computeCiede2000FromLab(
  lab1: LabColor,
  lab2: LabColor,
  kL = 1,
  kC = 1,
  kH = 1
): number {
  const { L: L1, a: a1, b: b1 } = lab1;
  const { L: L2, a: a2, b: b2 } = lab2;

  const C1 = Math.sqrt(a1 * a1 + b1 * b1);
  const C2 = Math.sqrt(a2 * a2 + b2 * b2);
  const Cbar = (C1 + C2) / 2;
  const Cbar7 = Math.pow(Cbar, 7);
  const G = 0.5 * (1 - Math.sqrt(Cbar7 / (Cbar7 + POW_25_7)));

  const a1Prime = (1 + G) * a1;
  const a2Prime = (1 + G) * a2;

  const C1Prime = Math.sqrt(a1Prime * a1Prime + b1 * b1);
  const C2Prime = Math.sqrt(a2Prime * a2Prime + b2 * b2);

  const h1Prime = a1Prime === 0 && b1 === 0 ? 0 : atan2Deg(b1, a1Prime);
  const h2Prime = a2Prime === 0 && b2 === 0 ? 0 : atan2Deg(b2, a2Prime);

  const deltaLPrime = L2 - L1;
  const deltaCPrime = C2Prime - C1Prime;

  let deltahPrime = 0;
  if (C1Prime * C2Prime !== 0) {
    const diff = h2Prime - h1Prime;
    if (Math.abs(diff) <= 180) {
      deltahPrime = diff;
    } else if (diff > 180) {
      deltahPrime = diff - 360;
    } else {
      deltahPrime = diff + 360;
    }
  }

  const deltaHPrime =
    2 * Math.sqrt(C1Prime * C2Prime) * Math.sin((deltahPrime * DEG_TO_RAD) / 2);

  const LbarPrime = (L1 + L2) / 2;
  const CbarPrime = (C1Prime + C2Prime) / 2;

  let hbarPrime = h1Prime + h2Prime;
  if (C1Prime * C2Prime !== 0) {
    const absDiff = Math.abs(h1Prime - h2Prime);
    if (absDiff <= 180) {
      hbarPrime = (h1Prime + h2Prime) / 2;
    } else if (h1Prime + h2Prime < 360) {
      hbarPrime = (h1Prime + h2Prime + 360) / 2;
    } else {
      hbarPrime = (h1Prime + h2Prime - 360) / 2;
    }
  }

  const T =
    1 -
    0.17 * Math.cos((hbarPrime - 30) * DEG_TO_RAD) +
    0.24 * Math.cos(2 * hbarPrime * DEG_TO_RAD) +
    0.32 * Math.cos((3 * hbarPrime + 6) * DEG_TO_RAD) -
    0.2 * Math.cos((4 * hbarPrime - 63) * DEG_TO_RAD);

  const deltaTheta =
    30 * Math.exp(-Math.pow((hbarPrime - 275) / 25, 2));
  const CbarPrime7 = Math.pow(CbarPrime, 7);
  const RC = 2 * Math.sqrt(CbarPrime7 / (CbarPrime7 + POW_25_7));

  const LbarPrimeMinus50Sq = Math.pow(LbarPrime - 50, 2);
  const SL =
    1 + (0.015 * LbarPrimeMinus50Sq) / Math.sqrt(20 + LbarPrimeMinus50Sq);
  const SC = 1 + 0.045 * CbarPrime;
  const SH = 1 + 0.015 * CbarPrime * T;

  const RT = -Math.sin(2 * deltaTheta * DEG_TO_RAD) * RC;

  const lTerm = deltaLPrime / (kL * SL);
  const cTerm = deltaCPrime / (kC * SC);
  const hTerm = deltaHPrime / (kH * SH);

  return Math.sqrt(lTerm * lTerm + cTerm * cTerm + hTerm * hTerm + RT * cTerm * hTerm);
}

/**
 * Computes CIEDE2000 ΔE00 between two sRGB HEX strings, rounded to 1 decimal place.
 */
export function computeCiede2000(hexA: string, hexB: string): number {
  const labA = hexToLab(hexA);
  const labB = hexToLab(hexB);
  return Number(computeCiede2000FromLab(labA, labB).toFixed(1));
}
