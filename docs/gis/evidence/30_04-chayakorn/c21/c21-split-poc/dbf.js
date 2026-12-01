// dBASE (.dbf) header parser and raw-record slicer/writer.
// Classic script attaching C21.dbf to globalThis.

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  /**
   * Parse .dbf header metadata and validate against expected record count.
   */
  function parseDbfHeader(dbfBytes, expectedRecordCount) {
    if (dbfBytes.length < 33) {
      throw new Error('Invalid .dbf file: shorter than minimum 33-byte header.');
    }

    const view = new DataView(dbfBytes.buffer, dbfBytes.byteOffset, dbfBytes.byteLength);
    const numRecords = view.getUint32(4, true);
    const headerLen = view.getUint16(8, true);
    const recordLen = view.getUint16(10, true);

    if (headerLen < 33 || headerLen > dbfBytes.length) {
      throw new Error(`Invalid .dbf header length: ${headerLen}.`);
    }
    if (recordLen < 1) {
      throw new Error(`Invalid .dbf record length: ${recordLen}.`);
    }

    const dataEnd = headerLen + numRecords * recordLen;
    if (dataEnd > dbfBytes.length) {
      throw new Error(
        `Corrupted .dbf: expected at least ${dataEnd} bytes for ${numRecords} records, got ${dbfBytes.length}.`
      );
    }

    if (expectedRecordCount !== undefined && numRecords !== expectedRecordCount) {
      throw new Error(
        `Record count mismatch: .shp has ${expectedRecordCount} records, .dbf has ${numRecords}.`
      );
    }

    const hasEofMarker = dataEnd < dbfBytes.length && dbfBytes[dataEnd] === 0x1a;

    return {
      numRecords,
      headerLen,
      recordLen,
      hasEofMarker,
    };
  }

  /**
   * Rebuild .dbf for a sorted list of source record indices.
   * Keeps header (field descriptors, LDID, date, terminator) and raw record bytes unchanged;
   * only updates the record count at bytes 4..7 and preserves the 0x1A EOF marker if present.
   */
  function writeDbfSubset(sourceDbfBytes, dbfMeta, recordIndices) {
    const { headerLen, recordLen, hasEofMarker } = dbfMeta;
    const n = recordIndices.length;
    const outLen = headerLen + n * recordLen + (hasEofMarker ? 1 : 0);
    const out = new Uint8Array(outLen);

    out.set(sourceDbfBytes.subarray(0, headerLen), 0);
    const outView = new DataView(out.buffer);
    outView.setUint32(4, n, true);

    let writePos = headerLen;
    for (let k = 0; k < n; k++) {
      const recStart = headerLen + recordIndices[k] * recordLen;
      out.set(sourceDbfBytes.subarray(recStart, recStart + recordLen), writePos);
      writePos += recordLen;
    }

    if (hasEofMarker) {
      out[writePos] = 0x1a;
    }

    return out;
  }

  C21.dbf = {
    parseDbfHeader,
    writeDbfSubset,
  };
})(globalThis);
