import { API_ERROR, ApiError } from './apiErrors';
import { fetchParts } from './fetchParts';
import { fetchWithRetry } from './fetchRetry';

vi.mock('./fetchRetry', () => ({ fetchWithRetry: vi.fn() }));

const reply = (status, body = {}) => ({ ok: status < 400, status, json: async () => body });
const respond = (byUrl) => fetchWithRetry.mockImplementation(async (url) => {
  if (byUrl[url] instanceof Error) throw byUrl[url];
  return byUrl[url];
});

test('ตัวเดียวล่ม → ค่าของตัวอื่นที่มาถึงแล้วยังอยู่ครบ', async () => {
  const down = new ApiError(API_ERROR.SERVER, 'HTTP 503', { status: 503 });
  respond({ a: reply(200, { v: 1 }), b: down, c: reply(200, { v: 3 }) });
  expect(await fetchParts(['a', 'b', 'c'])).toEqual([[{ v: 1 }, null, { v: 3 }], down]);
});

test('404 คือปีนั้นไม่มีภาพดาวเทียม ไม่นับเป็นความล้มเหลว แต่ 4xx อื่นนับ', async () => {
  respond({ a: reply(200, { v: 1 }), b: reply(404, { detail: 'ไม่พบภาพ' }) });
  expect(await fetchParts(['a', 'b'])).toEqual([[{ v: 1 }, null], null]);
  respond({ a: reply(404), b: reply(401), c: reply(422) });
  const [, failure] = await fetchParts(['a', 'b', 'c']);
  expect(failure.status).toBe(401);
});

test('ผู้เรียกยกเลิก → โยน AbortError ออกไป ไม่กลายเป็นความล้มเหลว', async () => {
  respond({ a: reply(200), b: Object.assign(new Error('x'), { name: 'AbortError' }) });
  await expect(fetchParts(['a', 'b'])).rejects.toMatchObject({ name: 'AbortError' });
});
