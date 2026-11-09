export const landscapes: Record<'day' | 'night', { folder: string; layers: number[]; depths: number[] }>;
export function landscapeLayout(width: number, height: number, scrollY?: number, reducedMotion?: boolean): { width: number; height: number; left: number; top: number; offsets: number[] };
