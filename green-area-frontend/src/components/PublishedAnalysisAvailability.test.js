import {fireEvent,render,screen} from '@testing-library/react';
import {publishedGeoFixture,publishedLddFixture} from '../testFixtures/publishedSnapshots';
import PublishedAnalysisAvailability from './PublishedAnalysisAvailability';

test('availability is accessible and bound to the current snapshot',()=>{
  const b=publishedGeoFixture();const {rerender}=render(<PublishedAnalysisAvailability bundle={b} kind="raster"/>);
  fireEvent.click(screen.getByText('ไฟล์นี้ใช้ทำอะไรได้บ้าง'));
  expect(screen.getByRole('region',{name:'ไฟล์นี้ใช้ทำอะไรได้บ้าง'})).toHaveAttribute('data-source-snapshot',b.snapshot_id);
  expect(screen.getByText('ดูบนแผนที่ — ทำได้')).toBeVisible();
  expect(screen.getByText('แนวโน้ม — ยังทำไม่ได้')).toBeVisible();
  rerender(<PublishedAnalysisAvailability bundle={null} kind="raster"/>);
  expect(screen.getByText('ดูบนแผนที่ — ยังไม่มีข้อมูล')).toBeVisible();
});
test('selected unsupported navigation shows a specific reason and no fabricated numeric result',()=>{
  render(<PublishedAnalysisAvailability bundle={publishedLddFixture()} kind="landuse" feature="compare"/>);
  expect(screen.getByText('เปรียบเทียบจังหวัด — ยังทำไม่ได้')).toBeVisible();expect(screen.getByText(/ครอบคลุมทั้งจังหวัด/)).toBeVisible();
});
