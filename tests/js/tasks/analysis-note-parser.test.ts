import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { parseAnalysisNotes } from '../../../web/lib/parse-analysis';
const cases = JSON.parse(readFileSync(new URL('../../fixtures/analysis-notes.json', import.meta.url), 'utf8')) as Record<string,{short:string;valid:string}>;

describe('analysis markers keep their paragraph and leave following prose visible', () => {
  for (const [lang, note] of Object.entries(cases)) {
    it(`${lang}: the explanation after an exclusion stays prose`, () => {
      for (const text of [note.valid, note.valid.replaceAll('\n','\\n')]) {
        const parsed = parseAnalysisNotes(text);
        expect(parsed.excluded?.tag).toBe('DEAD_LINK');
        expect(parsed.excluded?.text).toBe(note.valid.split('\n\n')[0]!.replace('EXCLUDED: [DEAD_LINK] ',''));
        expect(parsed.prose).toBe(note.valid.split('\n\n')[1]);
      }
    });
  }
  it('keeps legacy multi-line reasons intact when there is no blank line', () => {
    const text = 'EXCLUDED: [GEO] The location is outside the declared area.\nThe listing explicitly requires local attendance.';
    const parsed = parseAnalysisNotes(text);
    expect(parsed.excluded?.text).toBe(text.replace('EXCLUDED: [GEO] ',''));
    expect(parsed.prose).toBe('');
  });
  it('separates a mismatch from prose and still stops at a later metadata token', () => {
    const parsed = parseAnalysisNotes('NOTE_MISMATCH: [STACK] A required framework is missing.\nA second reason on the same paragraph.\n\nThe adjacent skills could support a transition.\nDEGREE: not required');
    expect(parsed.mismatches[0]?.text).toContain('A second reason');
    expect(parsed.mismatches[0]?.text).not.toContain('adjacent');
    expect(parsed.prose).toBe('The adjacent skills could support a transition.');
    expect(parsed.meta).toEqual([{key:'degree',value:'not required'}]);
  });
  it('preserves ordinary free notes and metadata-free old formats', () => {
    const text = 'The saved listing contains a suitable role. New evidence could change the current judgement.';
    expect(parseAnalysisNotes(text)).toMatchObject({raw:true,prose:text,excluded:null,mismatches:[]});
  });
});
