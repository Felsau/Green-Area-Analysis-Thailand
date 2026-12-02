'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

function loadLibraries(rootDir) {
  const scripts = ['utm.js', 'zip.js', 'shp.js', 'dbf.js', 'geom.js', 'core.js'];
  for (const file of scripts) {
    const fullPath = path.join(rootDir, file);
    const code = fs.readFileSync(fullPath, 'utf8');
    vm.runInThisContext(code, { filename: fullPath });
  }
}

function formatMiB(bytes) {
  return (bytes / (1024 * 1024)).toFixed(2);
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length < 4) {
    console.error(
      'Usage: node test/run_split_node.js <districts.json> "<Province EN>" <province.zip> <outdir> [tambons.geojson]'
    );
    process.exit(1);
  }

  const [districtsPath, province, zipPath, outdir, tambonsPath] = args;
  const rootDir = path.resolve(__dirname, '..');
  loadLibraries(rootDir);

  const districtsGeojson = JSON.parse(fs.readFileSync(districtsPath, 'utf8'));
  const tambonsGeojson = tambonsPath ? JSON.parse(fs.readFileSync(tambonsPath, 'utf8')) : null;
  const zipBytes = new Uint8Array(fs.readFileSync(zipPath));

  let lastAssignLog = -1;
  const result = await globalThis.C21.core.splitProvince(
    zipBytes,
    districtsGeojson,
    province,
    (phase, done, total) => {
      if (phase === 'assign') {
        if (done === total || done - lastAssignLog >= 25000) {
          lastAssignLog = done;
          console.error(`[${phase}] ${done}/${total}`);
        }
      } else if (done === total) {
        console.error(`[${phase}] ${done}/${total}`);
      }
    },
    tambonsGeojson ? { tambonsGeojson } : {}
  );

  fs.mkdirSync(outdir, { recursive: true });

  const tambonRows = [];
  const districtRows = result.districts.map((d) => {
    const zipByteLength = d.zipBytes ? d.zipBytes.length : 0;
    if (d.zipBytes && d.zipName) {
      fs.writeFileSync(path.join(outdir, d.zipName), d.zipBytes);
    }
    if (d.tambonSplit && Array.isArray(d.tambons)) {
      for (const t of d.tambons) {
        const tZipByteLength = t.zipBytes ? t.zipBytes.length : 0;
        if (t.zipBytes && t.zipName) {
          fs.writeFileSync(path.join(outdir, t.zipName), t.zipBytes);
        }
        tambonRows.push({
          district: d.name,
          adm3_pcode: t.adm3_pcode,
          adm3_name: t.adm3_name,
          adm3_name1: t.adm3_name1,
          records: t.records,
          vertices: t.vertices,
          reassigned: t.reassigned,
          zipName: t.zipName,
          zipBytes: tZipByteLength,
          memberSizes: t.memberSizes,
          uncompressedTotal: t.uncompressedTotal,
          limits: t.limits,
        });
      }
    }
    const row = {
      name: d.name,
      name_th: d.name_th,
      records: d.records,
      vertices: d.vertices,
      zipName: d.zipName,
      zipBytes: zipByteLength,
      memberSizes: d.memberSizes,
      uncompressedTotal: d.uncompressedTotal,
      limits: d.limits,
    };
    if (d.tambonSplit) {
      row.tambonSplit = true;
    }
    return row;
  });

  if (result.nullZip && result.nullZip.zipBytes) {
    fs.writeFileSync(path.join(outdir, result.nullZip.zipName), result.nullZip.zipBytes);
  }

  const summary = {
    meta: {
      layer: result.meta.layer,
      zone: result.meta.zone,
      cpgText: result.meta.cpgText,
      records: result.meta.records,
      vertices: result.meta.vertices,
    },
    timings: result.timings,
    districts: districtRows,
    tambons: tambonRows,
    nullRecords: result.nullRecords,
    movedRecords: result.movedRecords,
    recordsIn: result.recordsIn,
    recordsOut: result.recordsOut,
    districtNames: result.districtNames,
    assignment: Array.from(result.assignment),
  };

  fs.writeFileSync(path.join(outdir, 'summary.json'), JSON.stringify(summary, null, 2));

  console.log(
    `Layer: ${summary.meta.layer} | UTM Zone: ${summary.meta.zone}N | .cpg: ${
      summary.meta.cpgText ?? 'none'
    }`
  );
  console.log(
    `Timings: read=${summary.timings.read_ms.toFixed(1)}ms, assign=${summary.timings.assign_ms.toFixed(
      1
    )}ms, write=${summary.timings.write_ms.toFixed(1)}ms`
  );
  console.log('');
  console.log(
    `${'District'.padEnd(28)} ${'Records'.padStart(9)} ${'Vertices'.padStart(11)} ${'ZIP(MiB)'.padStart(9)}  Limits`
  );
  console.log('-'.repeat(80));
  for (const row of districtRows) {
    const limitsText = row.records === 0 ? 'EMPTY' : row.limits.length ? row.limits.join(',') : 'OK';
    console.log(
      `${row.name.slice(0, 28).padEnd(28)} ${String(row.records).padStart(9)} ${String(
        row.vertices
      ).padStart(11)} ${formatMiB(row.zipBytes).padStart(9)}  ${limitsText}`
    );
    if (row.tambonSplit) {
      for (const t of tambonRows) {
        if (t.district !== row.name) continue;
        const tLimits = t.limits.length ? t.limits.join(',') : 'OK';
        const label = `  -> ${t.adm3_pcode} ${t.adm3_name}`.slice(0, 28);
        console.log(
          `${label.padEnd(28)} ${String(t.records).padStart(9)} ${String(
            t.vertices
          ).padStart(11)} ${formatMiB(t.zipBytes).padStart(9)}  ${tLimits} (reassigned=${t.reassigned})`
        );
      }
    }
  }
  console.log('-'.repeat(80));
  console.log(
    `Totals: in=${summary.recordsIn}, out=${summary.recordsOut}, null=${summary.nullRecords}, moved=${summary.movedRecords}`
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
