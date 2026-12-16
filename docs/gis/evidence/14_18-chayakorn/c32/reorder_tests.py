import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
edit(D + 'GisWording.test.js', [
("""  await screen.findByRole('button', { name: 'ดูงานประมวลผล 2' });
  expect(screen.getByText(/^ข้อมูลจำลอง · NDVI/)).toBeInTheDocument();
  expect(screen.getByText(/^Google Earth Engine · NDVI/)).toBeInTheDocument();
  expectPlainThai('processing list');
""", """  await screen.findByRole('button', { name: 'ดูงานประมวลผล 2' });
  expectPlainThai('processing list');
  expect(screen.getByText(/^ข้อมูลจำลอง · NDVI/)).toBeInTheDocument();
  expect(screen.getByText(/^Google Earth Engine · NDVI/)).toBeInTheDocument();
"""),
("""  const detail = await screen.findByRole('region', { name: 'รายละเอียดงานประมวลผล' });
  expect((await within(detail).findAllByText('ผลประมวลผลจากข้อมูลจำลอง')).length).toBe(2);
  await within(detail).findByText(/retry_requested/);
  expectPlainThai('synthetic job detail');
""", """  const detail = await screen.findByRole('region', { name: 'รายละเอียดงานประมวลผล' });
  await within(detail).findByText(/retry_requested/);
  expect(within(detail).getAllByText('mean: 0.5')).toHaveLength(2);
  expectPlainThai('synthetic job detail');
  expect(within(detail).getAllByText('ผลประมวลผลจากข้อมูลจำลอง')).toHaveLength(2);
"""),
("""  await within(detail).findByRole('region', { name: 'เปิดใช้ GeoTIFF ใน Local Dashboard' });
  await within(detail).findByText(/มีใบรับรองผลเตรียมข้อมูล/);
  fireEvent.click(within(detail).getByText('เตรียมข้อมูล / ดูตัวอย่าง GeoTIFF'));
  await within(detail).findByRole('img');
  expectPlainThai('GeoTIFF dataset detail');
""", """  const publication = await within(detail).findByRole('region', { name: 'เปิดใช้ GeoTIFF ใน Local Dashboard' });
  await waitFor(() => expect(within(publication).getByRole('button', { name: 'ถอน GeoTIFF (ไม่แทนที่)' })).toBeInTheDocument());
  await waitFor(() => expect(publication.querySelectorAll('p').length).toBeGreaterThan(1));
  fireEvent.click(within(detail).getByText('เตรียมข้อมูล / ดูตัวอย่าง GeoTIFF'));
  await within(detail).findByRole('img');
  expectPlainThai('GeoTIFF dataset detail');
  expect(within(publication).getByText(/มีใบรับรองผลเตรียมข้อมูล/)).toBeInTheDocument();
"""),
("""  await within(form).findByLabelText('ชนิดค่าในไฟล์');
  expectPlainThai('GeoTIFF upload form');
""", """  await within(form).findByLabelText('ไฟล์ GeoTIFF');
  expectPlainThai('GeoTIFF upload form');
  expect(within(form).getByLabelText('ชนิดค่าในไฟล์')).toBeInTheDocument();
"""),
("""  await screen.findByText('รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น');
  expect(screen.getByText('จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับชนิดค่าในไฟล์ที่เลือก')).toBeInTheDocument();
  expectPlainThai('GeoTIFF report');
""", """  await screen.findByText(/^รายงาน GeoTIFF/);
  expectPlainThai('GeoTIFF report');
  expect(screen.getByText('รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น')).toBeInTheDocument();
  expect(screen.getByText('จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับชนิดค่าในไฟล์ที่เลือก')).toBeInTheDocument();
"""),
("import { act, fireEvent, render, screen, within } from '@testing-library/react';", "import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';"),
])
print('ok')
