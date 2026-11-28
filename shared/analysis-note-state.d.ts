export function readSmallJson(path: string): unknown;
export function noteStatePath(home: string): string;
export function noteState(home: string): Record<string, { refusals: number }>;
export function noteHeldIds(home: string): number[];
export function changeNoteState(home: string, id: number, remove?: boolean): { count: number; firstHold: boolean };
