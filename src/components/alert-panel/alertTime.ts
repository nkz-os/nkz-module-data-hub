// When an Alert was issued: SDM dateIssued (as a string, a DateTime object or under
// its full IRI), else the earlier top-level observedAt, a reserved NGSI-LD name (PND-591).
const ISSUED_NAMES = [
  'dateIssued',
  'https://smartdatamodels.org/dataModel.Alert/dateIssued',
  'observedAt',
];

export function alertIssuedAt(alert: Record<string, unknown>): string | null {
  for (const name of ISSUED_NAMES) {
    let v = alert[name];
    if (v && typeof v === 'object' && '@value' in (v as Record<string, unknown>)) {
      v = (v as Record<string, unknown>)['@value'];
    }
    if (typeof v === 'string' && v) return v;
  }
  return null;
}
