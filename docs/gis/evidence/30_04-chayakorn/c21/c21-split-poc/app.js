// DOM bindings and UI rendering for the C21 Shapefile Splitter PoC.
// Classic script (requires utm.js, zip.js, shp.js, dbf.js, geom.js, core.js).

(function (global) {
  const C21 = global.C21;
  const MIB = 1024 * 1024;

  const geojsonInput = document.getElementById('geojsonInput');
  const geojsonInfo = document.getElementById('geojsonInfo');
  const provinceSelect = document.getElementById('provinceSelect');
  const provinceInfo = document.getElementById('provinceInfo');
  const zipInput = document.getElementById('zipInput');
  const zipInfo = document.getElementById('zipInfo');
  const tambonInput = document.getElementById('tambonInput');
  const tambonInfo = document.getElementById('tambonInfo');
  const runBtn = document.getElementById('runBtn');
  const progressLine = document.getElementById('progressLine');
  const errorBox = document.getElementById('errorBox');

  const summaryCard = document.getElementById('summaryCard');
  const metaLayer = document.getElementById('metaLayer');
  const metaPrj = document.getElementById('metaPrj');
  const metaCpg = document.getElementById('metaCpg');
  const metaRecords = document.getElementById('metaRecords');
  const metaVertices = document.getElementById('metaVertices');
  const timingBar = document.getElementById('timingBar');

  const resultsCard = document.getElementById('resultsCard');
  const downloadAllBtn = document.getElementById('downloadAllBtn');
  const resultsBody = document.getElementById('resultsBody');
  const resultsFoot = document.getElementById('resultsFoot');

  let loadedGeoJson = null;
  let loadedTambonGeoJson = null;
  let provinceCounts = new Map();
  let activeObjectUrls = [];
  let districtDownloads = [];

  function showError(message) {
    errorBox.textContent = message;
    errorBox.classList.add('visible');
  }

  function clearError() {
    errorBox.textContent = '';
    errorBox.classList.remove('visible');
  }

  function setProgress(text) {
    progressLine.textContent = text;
  }

  function formatMiB(bytes) {
    return (bytes / MIB).toFixed(2);
  }

  function formatInt(n) {
    return n.toLocaleString('en-US');
  }

  function formatMs(ms) {
    return ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${ms.toFixed(1)} ms`;
  }

  function revokeActiveUrls() {
    for (const url of activeObjectUrls) {
      URL.revokeObjectURL(url);
    }
    activeObjectUrls = [];
    districtDownloads = [];
  }

  function updateRunButtonState() {
    const ready = Boolean(loadedGeoJson && provinceSelect.value && zipInput.files?.length);
    runBtn.disabled = !ready;
  }

  function createBadge(text, className) {
    const span = document.createElement('span');
    span.className = `badge ${className}`;
    span.textContent = text;
    return span;
  }

  function formatLimitCode(code, item) {
    const zipLen = item.zipBytes ? item.zipBytes.length : 0;
    const memberValues = Object.values(item.memberSizes || {});
    const maxMember = memberValues.length ? Math.max(...memberValues) : 0;
    switch (code) {
      case 'ZIP_GT_20MIB':
        return `ZIP > 20 MiB (${formatMiB(zipLen)} MiB)`;
      case 'MEMBER_GT_20MIB':
        return `Member > 20 MiB (${formatMiB(maxMember)} MiB)`;
      case 'UNCOMPRESSED_GT_80MIB':
        return `Uncompressed > 80 MiB (${formatMiB(item.uncompressedTotal || 0)} MiB)`;
      case 'RECORDS_GT_100K':
        return `Records > 100,000 (${formatInt(item.records)})`;
      case 'VERTICES_GT_1M':
        return `Vertices > 1,000,000 (${formatInt(item.vertices)})`;
      default:
        return code;
    }
  }

  geojsonInput.addEventListener('change', async () => {
    clearError();
    loadedGeoJson = null;
    provinceCounts = new Map();
    provinceSelect.innerHTML = '<option value="">-- Loading... --</option>';
    provinceSelect.disabled = true;
    updateRunButtonState();

    const file = geojsonInput.files?.[0];
    if (!file) {
      provinceSelect.innerHTML = '<option value="">-- Load GeoJSON first --</option>';
      geojsonInfo.textContent = 'Select EPSG:4326 district polygons GeoJSON.';
      return;
    }

    try {
      setProgress('Loading districts GeoJSON...');
      const text = await file.text();
      const json = JSON.parse(text);

      if (json?.type !== 'FeatureCollection' || !Array.isArray(json.features)) {
        throw new Error('Invalid GeoJSON: expected a FeatureCollection.');
      }

      const counts = new Map();
      for (const feat of json.features) {
        const prov = feat?.properties?.province;
        if (!prov || typeof prov !== 'string') continue;
        counts.set(prov, (counts.get(prov) || 0) + 1);
      }

      if (counts.size === 0) {
        throw new Error('No features with a "province" property were found in the GeoJSON.');
      }

      loadedGeoJson = json;
      provinceCounts = counts;

      const provinces = Array.from(counts.keys()).sort((a, b) => a.localeCompare(b));
      provinceSelect.innerHTML = '<option value="">-- Select a province --</option>';
      for (const prov of provinces) {
        const opt = document.createElement('option');
        opt.value = prov;
        opt.textContent = `${prov} (${counts.get(prov)} districts)`;
        provinceSelect.appendChild(opt);
      }
      provinceSelect.disabled = false;

      geojsonInfo.textContent = `Loaded ${formatInt(json.features.length)} districts across ${provinces.length} provinces.`;
      provinceInfo.textContent = 'Select the province matching the LDD ZIP.';
      setProgress('Ready.');
    } catch (err) {
      showError(`GeoJSON error: ${err.message}`);
      provinceSelect.innerHTML = '<option value="">-- Load GeoJSON first --</option>';
      geojsonInfo.textContent = 'Failed to load GeoJSON.';
      setProgress('Error loading GeoJSON.');
    } finally {
      updateRunButtonState();
    }
  });

  provinceSelect.addEventListener('change', () => {
    clearError();
    const prov = provinceSelect.value;
    if (prov && provinceCounts.has(prov)) {
      provinceInfo.textContent = `${provinceCounts.get(prov)} districts selected in ${prov}.`;
    } else {
      provinceInfo.textContent = 'Distinct provinces from GeoJSON.';
    }
    updateRunButtonState();
  });

  zipInput.addEventListener('change', () => {
    clearError();
    const file = zipInput.files?.[0];
    if (file) {
      zipInfo.textContent = `${file.name} (${formatMiB(file.size)} MiB)`;
    } else {
      zipInfo.textContent = 'Must contain a single LU_*.shp layer (30-130 MB supported).';
    }
    updateRunButtonState();
  });

  tambonInput.addEventListener('change', async () => {
    clearError();
    loadedTambonGeoJson = null;

    const file = tambonInput.files?.[0];
    if (!file) {
      tambonInfo.textContent = 'Optional: split districts exceeding limits by tambon.';
      return;
    }

    try {
      setProgress('Loading tambon GeoJSON...');
      const text = await file.text();
      const json = JSON.parse(text);

      if (json?.type !== 'FeatureCollection' || !Array.isArray(json.features)) {
        throw new Error('Invalid tambon GeoJSON: expected a FeatureCollection.');
      }

      loadedTambonGeoJson = json;
      tambonInfo.textContent = `Loaded ${formatInt(json.features.length)} tambon features.`;
      setProgress('Ready.');
    } catch (err) {
      showError(`Tambon GeoJSON error: ${err.message}`);
      tambonInfo.textContent = 'Failed to load tambon GeoJSON.';
      setProgress('Error loading tambon GeoJSON.');
    }
  });

  downloadAllBtn.addEventListener('click', async () => {
    if (districtDownloads.length === 0) return;
    downloadAllBtn.disabled = true;
    try {
      for (let i = 0; i < districtDownloads.length; i++) {
        const item = districtDownloads[i];
        setProgress(`Triggering download ${i + 1} / ${districtDownloads.length}: ${item.filename}`);
        const a = document.createElement('a');
        a.href = item.url;
        a.download = item.filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        if (i + 1 < districtDownloads.length) {
          await new Promise((r) => setTimeout(r, 200));
        }
      }
      setProgress(`Triggered ${districtDownloads.length} ZIP downloads.`);
    } finally {
      downloadAllBtn.disabled = false;
    }
  });

  function appendLimitsCell(tr, item, emptyLabel) {
    const tdLimits = document.createElement('td');
    if (emptyLabel) {
      tdLimits.textContent = emptyLabel;
    } else if (item.limits.length === 0) {
      tdLimits.appendChild(createBadge('OK', 'badge-ok'));
    } else {
      for (const code of item.limits) {
        tdLimits.appendChild(createBadge(formatLimitCode(code, item), 'badge-warn'));
      }
    }
    tr.appendChild(tdLimits);
  }

  function appendDownloadCell(tr, item, includeInDownloadAll) {
    const tdDl = document.createElement('td');
    if (item.zipBytes && item.zipName) {
      const blob = new Blob([item.zipBytes], { type: 'application/zip' });
      const url = URL.createObjectURL(blob);
      activeObjectUrls.push(url);
      if (includeInDownloadAll) {
        districtDownloads.push({ url, filename: item.zipName });
      }

      const a = document.createElement('a');
      a.className = 'dl-link';
      a.href = url;
      a.download = item.zipName;
      a.textContent = 'Download ZIP';
      tdDl.appendChild(a);
    } else {
      tdDl.textContent = '-';
    }
    tr.appendChild(tdDl);
  }

  function renderResult(result) {
    metaLayer.textContent = result.meta.layer;
    metaPrj.textContent = result.meta.zoneLabel || `WGS 84 / UTM zone ${result.meta.zone}N`;
    metaCpg.textContent =
      result.meta.cpgText !== null
        ? `Present: "${result.meta.cpgText || '(empty)'}"`
        : 'Not present';
    metaRecords.textContent = formatInt(result.meta.records);
    metaVertices.textContent = formatInt(result.meta.vertices);

    timingBar.innerHTML = '';
    const timingLabels = [
      `Read (unzip + parse headers): ${formatMs(result.timings.read_ms)}`,
      `Assign districts: ${formatMs(result.timings.assign_ms)}`,
      `Write ZIPs: ${formatMs(result.timings.write_ms)}`,
      `Total: ${formatMs(result.timings.read_ms + result.timings.assign_ms + result.timings.write_ms)}`,
    ];
    for (const label of timingLabels) {
      const span = document.createElement('span');
      span.textContent = label;
      timingBar.appendChild(span);
    }
    summaryCard.classList.remove('hidden');

    resultsBody.innerHTML = '';
    resultsFoot.innerHTML = '';

    let totalZipBytes = 0;
    let totalTambons = 0;
    let totalTambonReassigned = 0;

    for (const dist of result.districts) {
      const tr = document.createElement('tr');

      const tdEn = document.createElement('td');
      tdEn.textContent = dist.name;
      tr.appendChild(tdEn);

      const tdTh = document.createElement('td');
      tdTh.textContent = dist.name_th || '-';
      tr.appendChild(tdTh);

      const tdRec = document.createElement('td');
      tdRec.className = 'num';
      tdRec.textContent = formatInt(dist.records);
      tr.appendChild(tdRec);

      const tdVert = document.createElement('td');
      tdVert.className = 'num';
      tdVert.textContent = formatInt(dist.vertices);
      tr.appendChild(tdVert);

      const tdReassigned = document.createElement('td');
      tdReassigned.className = 'num';
      tdReassigned.textContent = '-';
      tr.appendChild(tdReassigned);

      const zipLen = dist.zipBytes ? dist.zipBytes.length : 0;
      totalZipBytes += zipLen;

      const tdZip = document.createElement('td');
      tdZip.className = 'num';
      tdZip.textContent = zipLen > 0 ? formatMiB(zipLen) : '-';
      tr.appendChild(tdZip);

      appendLimitsCell(tr, dist, dist.records === 0 ? 'Empty (no ZIP)' : null);
      appendDownloadCell(tr, dist, true);
      resultsBody.appendChild(tr);

      if (dist.tambonSplit && Array.isArray(dist.tambons)) {
        for (const t of dist.tambons) {
          totalTambons++;
          totalTambonReassigned += t.reassigned;

          const tTr = document.createElement('tr');
          tTr.className = 'tambon-row';

          const tEn = document.createElement('td');
          tEn.className = 'tambon-cell';
          tEn.textContent = `\u21B3 ${t.adm3_pcode} ${t.adm3_name}`;
          tTr.appendChild(tEn);

          const tTh = document.createElement('td');
          tTh.textContent = t.adm3_name1 || '-';
          tTr.appendChild(tTh);

          const tRec = document.createElement('td');
          tRec.className = 'num';
          tRec.textContent = formatInt(t.records);
          tTr.appendChild(tRec);

          const tVert = document.createElement('td');
          tVert.className = 'num';
          tVert.textContent = formatInt(t.vertices);
          tTr.appendChild(tVert);

          const tReassigned = document.createElement('td');
          tReassigned.className = 'num';
          tReassigned.textContent = formatInt(t.reassigned);
          tTr.appendChild(tReassigned);

          const tZipLen = t.zipBytes ? t.zipBytes.length : 0;
          totalZipBytes += tZipLen;

          const tZip = document.createElement('td');
          tZip.className = 'num';
          tZip.textContent = tZipLen > 0 ? formatMiB(tZipLen) : '-';
          tTr.appendChild(tZip);

          appendLimitsCell(tTr, t, null);
          appendDownloadCell(tTr, t, true);
          resultsBody.appendChild(tTr);
        }
      }
    }

    if (result.nullRecords > 0 && result.nullZip) {
      const nz = result.nullZip;
      const nzLen = nz.zipBytes.length;
      totalZipBytes += nzLen;

      const tr = document.createElement('tr');

      const tdEn = document.createElement('td');
      tdEn.appendChild(createBadge('_NULL_', 'badge-null'));
      tdEn.append(' Null shapes bucket');
      tr.appendChild(tdEn);

      const tdTh = document.createElement('td');
      tdTh.textContent = '-';
      tr.appendChild(tdTh);

      const tdRec = document.createElement('td');
      tdRec.className = 'num';
      tdRec.textContent = formatInt(result.nullRecords);
      tr.appendChild(tdRec);

      const tdVert = document.createElement('td');
      tdVert.className = 'num';
      tdVert.textContent = '0';
      tr.appendChild(tdVert);

      const tdReassigned = document.createElement('td');
      tdReassigned.className = 'num';
      tdReassigned.textContent = '-';
      tr.appendChild(tdReassigned);

      const tdZip = document.createElement('td');
      tdZip.className = 'num';
      tdZip.textContent = formatMiB(nzLen);
      tr.appendChild(tdZip);

      const nullItem = { ...nz, records: result.nullRecords, vertices: 0 };
      appendLimitsCell(tr, nullItem, null);
      appendDownloadCell(tr, nz, false);
      resultsBody.appendChild(tr);
    }

    const totalWithNull = result.recordsOut + result.nullRecords;
    const footTr = document.createElement('tr');

    const fDist = document.createElement('td');
    fDist.colSpan = 2;
    fDist.textContent =
      `Totals (${result.districts.length} districts` +
      (totalTambons > 0 ? `, ${totalTambons} tambon ZIPs` : '') +
      `; _NULL_: ${formatInt(result.nullRecords)})`;
    footTr.appendChild(fDist);

    const fRec = document.createElement('td');
    fRec.className = 'num';
    fRec.textContent = `${formatInt(result.recordsIn)} in = ${formatInt(result.recordsOut)} + ${formatInt(result.nullRecords)} (${formatInt(totalWithNull)} out)`;
    footTr.appendChild(fRec);

    const fVert = document.createElement('td');
    fVert.className = 'num';
    fVert.textContent = formatInt(result.meta.vertices);
    footTr.appendChild(fVert);

    const fReassigned = document.createElement('td');
    fReassigned.className = 'num';
    fReassigned.textContent = totalTambons > 0 ? formatInt(totalTambonReassigned) : '-';
    footTr.appendChild(fReassigned);

    const fZip = document.createElement('td');
    fZip.className = 'num';
    fZip.textContent = formatMiB(totalZipBytes);
    footTr.appendChild(fZip);

    const fMoved = document.createElement('td');
    fMoved.colSpan = 2;
    fMoved.textContent = `Moved to nearest district: ${formatInt(result.movedRecords)}`;
    footTr.appendChild(fMoved);

    resultsFoot.appendChild(footTr);

    downloadAllBtn.disabled = districtDownloads.length === 0;
    resultsCard.classList.remove('hidden');
  }

  runBtn.addEventListener('click', async () => {
    clearError();
    revokeActiveUrls();

    const province = provinceSelect.value;
    const zipFile = zipInput.files?.[0];
    if (!loadedGeoJson || !province || !zipFile) {
      showError('Please select the GeoJSON file, a province, and the LDD province ZIP.');
      return;
    }

    runBtn.disabled = true;
    geojsonInput.disabled = true;
    provinceSelect.disabled = true;
    zipInput.disabled = true;
    tambonInput.disabled = true;
    downloadAllBtn.disabled = true;
    summaryCard.classList.add('hidden');
    resultsCard.classList.add('hidden');

    try {
      setProgress(`Loading ZIP into memory (${formatMiB(zipFile.size)} MiB)...`);
      const zipBytes = new Uint8Array(await zipFile.arrayBuffer());

      const options = loadedTambonGeoJson ? { tambonsGeojson: loadedTambonGeoJson } : {};
      const result = await C21.core.splitProvince(
        zipBytes,
        loadedGeoJson,
        province,
        (phase, done, total) => {
          if (phase === 'read') {
            setProgress(`Phase 1/3 (read): step ${done} / ${total}`);
          } else if (phase === 'assign') {
            setProgress(`Phase 2/3 (assign): ${formatInt(done)} / ${formatInt(total)} records`);
          } else if (phase === 'write') {
            setProgress(`Phase 3/3 (write): ${done} / ${total} districts`);
          } else if (phase === 'tambon') {
            setProgress(`Phase 3b (tambon): ${done} / ${total} exceeded district(s)`);
          }
        },
        options
      );

      renderResult(result);
      const tambonCount = result.districts.reduce(
        (sum, d) => sum + (d.tambons ? d.tambons.length : 0),
        0
      );
      const districtCount = districtDownloads.length - tambonCount;
      setProgress(
        `Done. Generated ${districtCount} district ZIP(s)` +
          (tambonCount > 0 ? ` + ${tambonCount} tambon ZIP(s)` : '') +
          (result.nullRecords > 0 ? ` + 1 _NULL_ ZIP.` : '.')
      );
    } catch (err) {
      console.error(err);
      showError(err?.message || String(err));
      setProgress('Failed.');
    } finally {
      geojsonInput.disabled = false;
      provinceSelect.disabled = !loadedGeoJson;
      zipInput.disabled = false;
      tambonInput.disabled = false;
      updateRunButtonState();
    }
  });
})(globalThis);
