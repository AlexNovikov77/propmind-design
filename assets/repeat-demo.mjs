import { STORAGE_KEY, emptyRegistry, createFinding } from './registry.mjs';

// FM-01: fictional source rows, not a saved registry or reviewer decisions.
const requests = [
  ['DEMO-101', '03.11.2026', 'DEMO-AHU-01', 20],
  ['DEMO-127', '06.11.2026', 'DEMO-AHU-01', 35],
  ['DEMO-129', '06.11.2026', 'DEMO-AHU-02', 50],
];

export function repeatDemoStorage() {
  const now = '2026-11-06T12:00:00.000Z';
  const demo = emptyRegistry(now);
  demo.findings = requests.map(([id, date, asset, y]) => {
    const record = createFinding({
      title: `[ДЕМО] ${id} — шум вентилятора`,
      project: '[ДЕМО] Офисный корпус', owner: '[ДЕМО] Диспетчер',
      pipeline: 'PDF Scan', severity: 'medium',
      sourceFile: 'DEMO_HVAC_LOG_R01.pdf', revision: 'Учебная R01',
      excerpt: `${id} · ${date} · ${asset} · Шум вентилятора`,
      location: { page: 1, x: 15, y, width: 60, height: 8 },
    }, { id, now });
    record.history[0].note = 'FM-01 · учебная запись';
    return record;
  });
  // Fresh per page load. Never read or overwrite the user's registry or backup.
  const values = new Map([[STORAGE_KEY, JSON.stringify(demo)]]);
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
}
