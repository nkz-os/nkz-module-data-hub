import { describe, expect, it } from 'vitest';
import { alertIssuedAt } from '../alertTime';

// PND-591: an Alert carries its issue time as SDM dateIssued; observedAt is the
// earlier top-level attribute (a reserved NGSI-LD name). Both are read.
describe('alertIssuedAt', () => {
  const at = '2026-11-02T10:00:00Z';

  it('reads dateIssued as a string or a DateTime object', () => {
    expect(alertIssuedAt({ dateIssued: at })).toBe(at);
    expect(alertIssuedAt({ dateIssued: { '@type': 'DateTime', '@value': at } })).toBe(at);
  });

  it('reads dateIssued under its full IRI', () => {
    expect(alertIssuedAt({ 'https://smartdatamodels.org/dataModel.Alert/dateIssued': at })).toBe(at);
  });

  it('prefers dateIssued over observedAt', () => {
    expect(alertIssuedAt({ dateIssued: at, observedAt: '2026-10-01T00:00:00Z' })).toBe(at);
  });

  it('falls back to observedAt', () => {
    expect(alertIssuedAt({ observedAt: at })).toBe(at);
  });

  it('is null without either', () => {
    expect(alertIssuedAt({})).toBeNull();
  });
});
