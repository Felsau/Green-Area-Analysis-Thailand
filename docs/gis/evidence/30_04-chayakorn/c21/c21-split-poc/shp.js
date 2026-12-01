// Shapefile (.shp and .shx) reader and writer for Polygon (5), PolygonZ (15), PolygonM (25), and Null (0).
// Classic script attaching C21.shp to globalThis.

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  const SUPPORTED_SHAPE_TYPES = new Set([0, 5, 15, 25]);

  /**
   * Parse .shp and .shx headers and index all records without copying geometry bytes.
   */
  function parseShapefile(shpBytes, shxBytes) {
    if (shpBytes.length < 100) {
      throw new Error('Invalid .shp file: shorter than 100-byte header.');
    }
    if (shxBytes.length < 100 || (shxBytes.length - 100) % 8 !== 0) {
      throw new Error('Invalid .shx file: invalid header or record index length.');
    }

    const shpView = new DataView(shpBytes.buffer, shpBytes.byteOffset, shpBytes.byteLength);
    const fileCode = shpView.getInt32(0, false);
    const version = shpView.getInt32(28, true);
    const shapeType = shpView.getInt32(32, true);

    if (fileCode !== 9994) {
      throw new Error(`Invalid .shp file code: expected 9994, got ${fileCode}.`);
    }
    if (version !== 1000) {
      throw new Error(`Unsupported .shp version: expected 1000, got ${version}.`);
    }
    if (!SUPPORTED_SHAPE_TYPES.has(shapeType)) {
      throw new Error(
        `Unsupported .shp shape type ${shapeType}. Only Polygon (5), PolygonZ (15), and PolygonM (25) are supported.`
      );
    }

    const shxRecordCount = (shxBytes.length - 100) / 8;
    const contentOffsets = new Uint32Array(shxRecordCount);
    const contentLengths = new Uint32Array(shxRecordCount);
    const numPartsArr = new Uint32Array(shxRecordCount);
    const numPointsArr = new Uint32Array(shxRecordCount);
    const isNullArr = new Uint8Array(shxRecordCount);

    let offset = 100;
    let recordCount = 0;
    let totalVertices = 0;
    let nullCount = 0;

    while (offset < shpBytes.length) {
      if (offset + 8 > shpBytes.length) {
        throw new Error(`Corrupted .shp: truncated record header at byte ${offset}.`);
      }
      const contentWords = shpView.getInt32(offset + 4, false);
      if (contentWords < 2) {
        throw new Error(`Corrupted .shp: invalid content length ${contentWords} words at byte ${offset}.`);
      }
      const contentBytes = contentWords * 2;
      const contentOffset = offset + 8;
      if (contentOffset + contentBytes > shpBytes.length) {
        throw new Error(`Corrupted .shp: record content extends past EOF at byte ${offset}.`);
      }

      if (recordCount >= shxRecordCount) {
        throw new Error(
          `Record count mismatch: .shp has more records than .shx (${shxRecordCount}).`
        );
      }

      const recType = shpView.getInt32(contentOffset, true);
      if (recType === 0) {
        isNullArr[recordCount] = 1;
        numPartsArr[recordCount] = 0;
        numPointsArr[recordCount] = 0;
        nullCount++;
      } else if (recType === 5 || recType === 15 || recType === 25) {
        if (contentBytes < 44) {
          throw new Error(`Corrupted .shp: polygon record too short at byte ${offset}.`);
        }
        const numParts = shpView.getInt32(contentOffset + 36, true);
        const numPoints = shpView.getInt32(contentOffset + 40, true);
        if (numParts < 0 || numPoints < 0) {
          throw new Error(`Corrupted .shp: negative part/point count at record ${recordCount + 1}.`);
        }
        const minExpectedBytes = 44 + 4 * numParts + 16 * numPoints;
        if (contentBytes < minExpectedBytes) {
          throw new Error(`Corrupted .shp: polygon record ${recordCount + 1} truncated.`);
        }
        isNullArr[recordCount] = 0;
        numPartsArr[recordCount] = numParts;
        numPointsArr[recordCount] = numPoints;
        totalVertices += numPoints;
      } else {
        throw new Error(
          `Unsupported shape type ${recType} in record ${recordCount + 1}. Expected 0, 5, 15, or 25.`
        );
      }

      contentOffsets[recordCount] = contentOffset;
      contentLengths[recordCount] = contentBytes;
      recordCount++;
      offset = contentOffset + contentBytes;
    }

    if (recordCount !== shxRecordCount) {
      throw new Error(
        `Record count mismatch: .shp has ${recordCount} records, .shx has ${shxRecordCount}.`
      );
    }

    return {
      shapeType,
      recordCount,
      nullCount,
      totalVertices,
      contentOffsets,
      contentLengths,
      numPartsArr,
      numPointsArr,
      isNullArr,
    };
  }

  /**
   * Rebuild .shp and .shx buffers for a sorted list of source record indices.
   * Keeps record content bytes identical and renumbers record numbers 1..n.
   */
  function writeShpAndShx(sourceShpBytes, parsedShp, recordIndices) {
    const n = recordIndices.length;
    let totalShpBytes = 100;
    for (let k = 0; k < n; k++) {
      totalShpBytes += 8 + parsedShp.contentLengths[recordIndices[k]];
    }

    const outShp = new Uint8Array(totalShpBytes);
    const outShx = new Uint8Array(100 + n * 8);
    const srcView = new DataView(
      sourceShpBytes.buffer,
      sourceShpBytes.byteOffset,
      sourceShpBytes.byteLength
    );
    const shpView = new DataView(outShp.buffer);
    const shxView = new DataView(outShx.buffer);

    outShp.set(sourceShpBytes.subarray(0, 100), 0);

    let xmin = Infinity;
    let ymin = Infinity;
    let xmax = -Infinity;
    let ymax = -Infinity;
    let hasNonNull = false;

    let shpPos = 100;
    for (let k = 0; k < n; k++) {
      const idx = recordIndices[k];
      const cOff = parsedShp.contentOffsets[idx];
      const cLen = parsedShp.contentLengths[idx];
      const words = cLen >>> 1;

      if (parsedShp.isNullArr[idx] === 0) {
        hasNonNull = true;
        const rXmin = srcView.getFloat64(cOff + 4, true);
        const rYmin = srcView.getFloat64(cOff + 12, true);
        const rXmax = srcView.getFloat64(cOff + 20, true);
        const rYmax = srcView.getFloat64(cOff + 28, true);
        if (rXmin < xmin) xmin = rXmin;
        if (rYmin < ymin) ymin = rYmin;
        if (rXmax > xmax) xmax = rXmax;
        if (rYmax > ymax) ymax = rYmax;
      }

      const shxPos = 100 + k * 8;
      shxView.setInt32(shxPos, shpPos >>> 1, false);
      shxView.setInt32(shxPos + 4, words, false);

      shpView.setInt32(shpPos, k + 1, false);
      shpView.setInt32(shpPos + 4, words, false);

      outShp.set(sourceShpBytes.subarray(cOff, cOff + cLen), shpPos + 8);
      shpPos += 8 + cLen;
    }

    shpView.setInt32(24, totalShpBytes >>> 1, false);
    if (hasNonNull) {
      shpView.setFloat64(36, xmin, true);
      shpView.setFloat64(44, ymin, true);
      shpView.setFloat64(52, xmax, true);
      shpView.setFloat64(60, ymax, true);
    } else {
      shpView.setFloat64(36, 0, true);
      shpView.setFloat64(44, 0, true);
      shpView.setFloat64(52, 0, true);
      shpView.setFloat64(60, 0, true);
    }

    outShx.set(outShp.subarray(0, 100), 0);
    shxView.setInt32(24, outShx.length >>> 1, false);

    return { shp: outShp, shx: outShx };
  }

  C21.shp = {
    parseShapefile,
    writeShpAndShx,
  };
})(globalThis);
