import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { TOTAL_DISTRICTS } from './constants';

// The landing page shows TOTAL_DISTRICTS as how many districts the site covers, so it must
// equal what a user can actually pick: every polygon in the districts file except the two
// Songkhla Lake pieces, which GADM stores as district-level features.
test('TOTAL_DISTRICTS equals the selectable districts in thailand_districts.json', () => {
  // vitest runs from green-area-frontend/ (jsdom makes import.meta.url non-file)
  const path = resolve(process.cwd(), 'public/thailand_districts.json');
  const { features } = JSON.parse(readFileSync(path, 'utf8'));
  const districts = features.filter((f) => f.properties.name !== 'SongkhlaLake');
  expect(features.length - districts.length).toBe(2);
  expect(districts).toHaveLength(TOTAL_DISTRICTS);
});
