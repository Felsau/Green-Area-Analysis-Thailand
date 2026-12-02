// Pure orchestration logic for splitting a province LDD Shapefile ZIP by district.
// Classic script attaching C21.core to globalThis. Zero DOM dependencies (runs in Chrome 120+ and Node 22).

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  const MIB = 1024 * 1024;
  const LIMIT_ZIP_BYTES = 20 * MIB;
  const LIMIT_MEMBER_BYTES = 20 * MIB;
  const LIMIT_UNCOMPRESSED_BYTES = 80 * MIB;
  const LIMIT_RECORDS = 100_000;
  const LIMIT_VERTICES = 1_000_000;
  const YIELD_INTERVAL = 5000;

  function yieldToUi() {
    return new Promise((resolve) => setTimeout(resolve, 0));
  }

  function checkUploadLimits({ zipBytesLen, maxMemberBytes, uncompressedTotal, records, vertices }) {
    const limits = [];
    if (zipBytesLen > LIMIT_ZIP_BYTES) limits.push('ZIP_GT_20MIB');
    if (maxMemberBytes > LIMIT_MEMBER_BYTES) limits.push('MEMBER_GT_20MIB');
    if (uncompressedTotal > LIMIT_UNCOMPRESSED_BYTES) limits.push('UNCOMPRESSED_GT_80MIB');
    if (records > LIMIT_RECORDS) limits.push('RECORDS_GT_100K');
    if (vertices > LIMIT_VERTICES) limits.push('VERTICES_GT_1M');
    return limits;
  }

  function sanitizeFilenamePart(name) {
    return String(name || '')
      .trim()
      .replace(/ /g, '_')
      .replace(/[\\/]/g, '_');
  }

  async function buildSubsetZip({
    outBase,
    shpBytes,
    parsedShp,
    dbfBytes,
    dbfMeta,
    prjBytes,
    cpgBytes,
    indices,
    vertices,
  }) {
    const { shp, shx } = C21.shp.writeShpAndShx(shpBytes, parsedShp, indices);
    const dbf = C21.dbf.writeDbfSubset(dbfBytes, dbfMeta, indices);

    const memberFiles = [
      { name: `${outBase}.shp`, ext: 'shp', data: shp },
      { name: `${outBase}.shx`, ext: 'shx', data: shx },
      { name: `${outBase}.dbf`, ext: 'dbf', data: dbf },
      { name: `${outBase}.prj`, ext: 'prj', data: prjBytes },
    ];
    if (cpgBytes) {
      memberFiles.push({ name: `${outBase}.cpg`, ext: 'cpg', data: cpgBytes });
    }

    const memberSizes = {};
    let maxMemberBytes = 0;
    let uncompressedTotal = 0;
    for (const m of memberFiles) {
      const len = m.data.length;
      memberSizes[m.ext] = len;
      if (len > maxMemberBytes) maxMemberBytes = len;
      uncompressedTotal += len;
    }

    const zipOut = await C21.zip.buildZipBytes(memberFiles);
    const limits = checkUploadLimits({
      zipBytesLen: zipOut.length,
      maxMemberBytes,
      uncompressedTotal,
      records: indices.length,
      vertices,
    });

    return {
      zipName: `${outBase}.zip`,
      zipBytes: zipOut,
      memberSizes,
      uncompressedTotal,
      limits,
    };
  }

  /**
   * Split one whole-province LDD Shapefile ZIP into per-district ZIPs (and optionally by tambon
   * for any district that still exceeds upload limits).
   */
  async function splitProvince(zipBytes, districtsGeojson, province, onProgress, options = {}) {
    const notify = typeof onProgress === 'function' ? onProgress : () => {};
    const opts = options || {};
    const tambonsGeojson = opts.tambonsGeojson || null;

    if (!(zipBytes instanceof Uint8Array)) {
      throw new Error('zipBytes must be a Uint8Array.');
    }
    if (
      !districtsGeojson ||
      districtsGeojson.type !== 'FeatureCollection' ||
      !Array.isArray(districtsGeojson.features)
    ) {
      throw new Error('Invalid districtsGeojson: expected a FeatureCollection.');
    }
    if (
      tambonsGeojson !== null &&
      (tambonsGeojson.type !== 'FeatureCollection' || !Array.isArray(tambonsGeojson.features))
    ) {
      throw new Error('Invalid tambonsGeojson: expected a FeatureCollection.');
    }
    if (!province || typeof province !== 'string') {
      throw new Error('A province name must be provided.');
    }

    const provinceFeatures = districtsGeojson.features.filter(
      (f) => f?.properties?.province === province
    );
    if (provinceFeatures.length === 0) {
      throw new Error(`No districts found for province "${province}".`);
    }

    const sortedFeatures = [...provinceFeatures].sort((a, b) =>
      String(a.properties?.name || '').localeCompare(String(b.properties?.name || ''))
    );

    // ------------------------------------------------------------------
    // Phase 1: Read (unzip + parse headers)
    // ------------------------------------------------------------------
    const tReadStart = performance.now();
    notify('read', 0, 5);
    await yieldToUi();

    const entries = C21.zip.readZipDirectory(zipBytes);
    const luLayer = C21.zip.findLuLayerEntries(entries);
    notify('read', 1, 5);

    const prjBytes = await C21.zip.extractZipEntry(zipBytes, luLayer.prj);
    const prjText = new TextDecoder('utf-8', { fatal: false }).decode(prjBytes);
    const zoneInfo = C21.utm.parsePrjZone(prjText);
    notify('read', 2, 5);

    const cpgBytes = luLayer.cpg ? await C21.zip.extractZipEntry(zipBytes, luLayer.cpg) : null;
    const cpgText = cpgBytes
      ? new TextDecoder('utf-8', { fatal: false }).decode(cpgBytes).trim()
      : null;

    const shpBytes = await C21.zip.extractZipEntry(zipBytes, luLayer.shp);
    notify('read', 3, 5);
    const shxBytes = await C21.zip.extractZipEntry(zipBytes, luLayer.shx);
    const dbfBytes = await C21.zip.extractZipEntry(zipBytes, luLayer.dbf);
    notify('read', 4, 5);

    const parsedShp = C21.shp.parseShapefile(shpBytes, shxBytes);
    const dbfMeta = C21.dbf.parseDbfHeader(dbfBytes, parsedShp.recordCount);
    notify('read', 5, 5);

    const read_ms = performance.now() - tReadStart;

    // ------------------------------------------------------------------
    // Phase 2: Assign districts
    // ------------------------------------------------------------------
    const tAssignStart = performance.now();
    const totalRecords = parsedShp.recordCount;
    notify('assign', 0, totalRecords);
    await yieldToUi();

    const preparedDistricts = C21.geom.prepareProvinceDistricts(sortedFeatures, zoneInfo.zone);
    const districtNames = preparedDistricts.map((d) => d.name);
    const districtBuckets = preparedDistricts.map(() => []);
    const districtVertices = new Float64Array(preparedDistricts.length);
    const assignment = new Int32Array(totalRecords);
    const repPx = tambonsGeojson ? new Float64Array(totalRecords) : null;
    const repPy = tambonsGeojson ? new Float64Array(totalRecords) : null;
    const repLon = tambonsGeojson ? new Float64Array(totalRecords) : null;
    const repLat = tambonsGeojson ? new Float64Array(totalRecords) : null;
    const nullBucket = [];
    let movedRecords = 0;

    const shpView = new DataView(shpBytes.buffer, shpBytes.byteOffset, shpBytes.byteLength);

    for (let i = 0; i < totalRecords; i++) {
      if (parsedShp.isNullArr[i] === 1) {
        assignment[i] = -1;
        nullBucket.push(i);
      } else {
        const [px, py] = C21.geom.computeShpRecordSurfacePoint(
          shpView,
          parsedShp.contentOffsets[i],
          parsedShp.numPartsArr[i],
          parsedShp.numPointsArr[i]
        );
        const [lon, lat] = C21.utm.utmToLonLat(px, py, zoneInfo.zone);
        if (tambonsGeojson) {
          repPx[i] = px;
          repPy[i] = py;
          repLon[i] = lon;
          repLat[i] = lat;
        }
        let dIdx = C21.geom.findContainingDistrict(lon, lat, preparedDistricts);
        if (dIdx === -1) {
          dIdx = C21.geom.findNearestDistrictUtm(px, py, preparedDistricts);
          movedRecords++;
        }
        assignment[i] = dIdx;
        districtBuckets[dIdx].push(i);
        districtVertices[dIdx] += parsedShp.numPointsArr[i];
      }

      if ((i + 1) % YIELD_INTERVAL === 0) {
        notify('assign', i + 1, totalRecords);
        await yieldToUi();
      }
    }
    notify('assign', totalRecords, totalRecords);

    const assign_ms = performance.now() - tAssignStart;

    // ------------------------------------------------------------------
    // Phase 3: Write ZIPs
    // ------------------------------------------------------------------
    const tWriteStart = performance.now();
    const totalDistricts = preparedDistricts.length;
    const districts = [];
    let recordsOut = 0;

    notify('write', 0, totalDistricts);
    await yieldToUi();

    for (let d = 0; d < totalDistricts; d++) {
      const dist = preparedDistricts[d];
      const indices = districtBuckets[d];
      const vertices = districtVertices[d];

      if (indices.length === 0) {
        districts.push({
          name: dist.name,
          name_th: dist.nameTh,
          records: 0,
          vertices: 0,
          zipName: null,
          zipBytes: null,
          memberSizes: {},
          uncompressedTotal: 0,
          limits: [],
        });
      } else {
        const safeDist = sanitizeFilenamePart(dist.name);
        const outBase = `${luLayer.layerBasename}_${safeDist}`;
        const built = await buildSubsetZip({
          outBase,
          shpBytes,
          parsedShp,
          dbfBytes,
          dbfMeta,
          prjBytes,
          cpgBytes,
          indices,
          vertices,
        });
        recordsOut += indices.length;
        districts.push({
          name: dist.name,
          name_th: dist.nameTh,
          records: indices.length,
          vertices,
          ...built,
        });
      }

      notify('write', d + 1, totalDistricts);
      await yieldToUi();
    }

    let nullZip = null;
    if (nullBucket.length > 0) {
      const outBase = `${luLayer.layerBasename}__NULL_`;
      nullZip = await buildSubsetZip({
        outBase,
        shpBytes,
        parsedShp,
        dbfBytes,
        dbfMeta,
        prjBytes,
        cpgBytes,
        indices: nullBucket,
        vertices: 0,
      });
    }

    if (tambonsGeojson) {
      const exceededIndices = [];
      for (let d = 0; d < totalDistricts; d++) {
        if (districts[d].limits.length > 0) {
          exceededIndices.push(d);
        }
      }

      if (exceededIndices.length > 0) {
        notify('tambon', 0, exceededIndices.length);
        await yieldToUi();

        for (let eIdx = 0; eIdx < exceededIndices.length; eIdx++) {
          const d = exceededIndices[eIdx];
          const distResult = districts[d];
          const distTambonFeatures = tambonsGeojson.features.filter(
            (f) => f?.properties?.district === distResult.name
          );

          if (distTambonFeatures.length > 0) {
            const sortedTambons = [...distTambonFeatures].sort((a, b) =>
              String(a.properties?.adm3_pcode || '').localeCompare(
                String(b.properties?.adm3_pcode || '')
              )
            );
            const preparedTambons = C21.geom.prepareTambons(sortedTambons, zoneInfo.zone);
            const tambonBuckets = preparedTambons.map(() => []);
            const tambonVertices = new Float64Array(preparedTambons.length);
            const tambonReassigned = new Uint32Array(preparedTambons.length);
            const distIndices = districtBuckets[d];

            for (let k = 0; k < distIndices.length; k++) {
              const recIdx = distIndices[k];
              let tIdx = C21.geom.findContainingDistrict(
                repLon[recIdx],
                repLat[recIdx],
                preparedTambons
              );
              if (tIdx === -1) {
                tIdx = C21.geom.findNearestDistrictUtm(
                  repPx[recIdx],
                  repPy[recIdx],
                  preparedTambons
                );
                tambonReassigned[tIdx]++;
              }
              tambonBuckets[tIdx].push(recIdx);
              tambonVertices[tIdx] += parsedShp.numPointsArr[recIdx];

              if ((k + 1) % YIELD_INTERVAL === 0) {
                await yieldToUi();
              }
            }

            const districtOutBase = `${luLayer.layerBasename}_${sanitizeFilenamePart(distResult.name)}`;
            const tambonResults = [];
            for (let t = 0; t < preparedTambons.length; t++) {
              const tIndices = tambonBuckets[t];
              if (tIndices.length === 0) continue;

              const tambon = preparedTambons[t];
              const tVertices = tambonVertices[t];
              const tambonOutBase = `${districtOutBase}_${sanitizeFilenamePart(tambon.adm3_pcode)}`;
              const builtTambon = await buildSubsetZip({
                outBase: tambonOutBase,
                shpBytes,
                parsedShp,
                dbfBytes,
                dbfMeta,
                prjBytes,
                cpgBytes,
                indices: tIndices,
                vertices: tVertices,
              });
              tambonResults.push({
                adm3_pcode: tambon.adm3_pcode,
                adm3_name: tambon.adm3_name,
                adm3_name1: tambon.adm3_name1,
                records: tIndices.length,
                vertices: tVertices,
                reassigned: tambonReassigned[t],
                ...builtTambon,
              });
              await yieldToUi();
            }

            distResult.tambonSplit = true;
            distResult.tambons = tambonResults;
          }

          notify('tambon', eIdx + 1, exceededIndices.length);
          await yieldToUi();
        }
      }
    }

    const write_ms = performance.now() - tWriteStart;

    return {
      meta: {
        layer: luLayer.layerBasename,
        zone: zoneInfo.zone,
        zoneLabel: zoneInfo.label,
        cpgText,
        records: parsedShp.recordCount,
        vertices: parsedShp.totalVertices,
      },
      timings: {
        read_ms,
        assign_ms,
        write_ms,
      },
      districts,
      nullZip,
      nullRecords: nullBucket.length,
      movedRecords,
      recordsIn: parsedShp.recordCount,
      recordsOut,
      assignment,
      districtNames,
    };
  }

  C21.core = {
    splitProvince,
    LIMITS: {
      ZIP_BYTES: LIMIT_ZIP_BYTES,
      MEMBER_BYTES: LIMIT_MEMBER_BYTES,
      UNCOMPRESSED_BYTES: LIMIT_UNCOMPRESSED_BYTES,
      RECORDS: LIMIT_RECORDS,
      VERTICES: LIMIT_VERTICES,
    },
  };
})(globalThis);
