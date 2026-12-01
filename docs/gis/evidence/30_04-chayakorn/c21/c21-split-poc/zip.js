// Minimal ZIP reader (Central Directory, methods 0 and 8, ZIP64 detection)
// and deterministic ZIP writer (deflate-raw via CompressionStream, CRC32, DOS time 1980-01-01, UTF-8 flag).
// Classic script attaching C21.zip to globalThis. Works on Uint8Array in both Chrome 120+ and Node 22.

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  const EOCD_SIG = 0x06054b50;
  const ZIP64_EOCD_LOCATOR_SIG = 0x07064b50;
  const ZIP64_EOCD_SIG = 0x06064b50;
  const CD_SIG = 0x02014b50;
  const LFH_SIG = 0x04034b50;

  // DOS date/time for 1980-01-01 00:00:00
  const FIXED_DOS_TIME = 0x0000;
  const FIXED_DOS_DATE = 0x0021;
  const UTF8_FLAG = 0x0800;

  const utf8Encoder = new TextEncoder();
  const utf8Decoder = new TextDecoder('utf-8', { fatal: false });
  let legacyDecoder;
  try {
    legacyDecoder = new TextDecoder('windows-874', { fatal: false });
  } catch {
    legacyDecoder = new TextDecoder('latin1');
  }

  // Precomputed CRC-32 lookup table (IEEE 802.3)
  const CRC_TABLE = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    CRC_TABLE[i] = c >>> 0;
  }

  /** Compute unsigned 32-bit CRC-32 for a Uint8Array. */
  function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) {
      c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  async function inflateRaw(compressedBytes) {
    const ds = new DecompressionStream('deflate-raw');
    const stream = new Blob([compressedBytes]).stream().pipeThrough(ds);
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }

  async function deflateRaw(rawBytes) {
    const cs = new CompressionStream('deflate-raw');
    const stream = new Blob([rawBytes]).stream().pipeThrough(cs);
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }

  function asciiStartMatches(bytes, prefix) {
    if (bytes.length < prefix.length) return false;
    for (let i = 0; i < prefix.length; i++) {
      if (bytes[i] !== prefix.charCodeAt(i)) return false;
    }
    return true;
  }

  /**
   * Extract raw basename bytes after last '/' (0x2F) or '\' (0x5C),
   * then split into ASCII-safe stem & lowercase extension.
   */
  function parseMemberName(nameBytes, isUtf8) {
    let lastSlash = -1;
    for (let i = 0; i < nameBytes.length; i++) {
      const b = nameBytes[i];
      if (b === 0x2f || b === 0x5c) {
        lastSlash = i;
      }
    }
    const baseBytes = nameBytes.subarray(lastSlash + 1);
    const isDirectory = baseBytes.length === 0;

    const decoder = isUtf8 ? utf8Decoder : legacyDecoder;
    const decodedPath = decoder.decode(nameBytes);
    const decodedBase = decoder.decode(baseBytes);

    let asciiBase = '';
    for (let i = 0; i < baseBytes.length; i++) {
      const b = baseBytes[i];
      asciiBase += b < 0x80 ? String.fromCharCode(b) : '?';
    }

    const dotIdx = asciiBase.lastIndexOf('.');
    const stem = dotIdx >= 0 ? asciiBase.slice(0, dotIdx) : asciiBase;
    const ext = dotIdx >= 0 ? asciiBase.slice(dotIdx).toLowerCase() : '';
    const dirKey = decodedPath.slice(0, decodedPath.length - decodedBase.length);

    return {
      isDirectory,
      decodedPath,
      decodedBase,
      dirKey,
      stem,
      ext,
      startsWithMacOsx: nameBytes.length >= 9 && asciiStartMatches(nameBytes, '__MACOSX/'),
    };
  }

  /**
   * Parse ZIP Central Directory from a Uint8Array and validate against ZIP64.
   */
  function readZipDirectory(zipBytes) {
    const fileSize = zipBytes.length;
    if (fileSize < 22) {
      throw new Error('File is too small to be a valid ZIP archive.');
    }

    const tailLen = Math.min(fileSize, 65535 + 22);
    const tailStart = fileSize - tailLen;
    const view = new DataView(zipBytes.buffer, zipBytes.byteOffset, zipBytes.byteLength);

    let eocdOffset = -1;
    for (let i = fileSize - 22; i >= tailStart; i--) {
      if (view.getUint32(i, true) === EOCD_SIG) {
        const commentLen = view.getUint16(i + 20, true);
        if (i + 22 + commentLen === fileSize) {
          eocdOffset = i;
          break;
        }
      }
    }

    if (eocdOffset < 0) {
      throw new Error('End of Central Directory (EOCD) signature not found. Not a valid ZIP file.');
    }

    if (eocdOffset >= 20 && view.getUint32(eocdOffset - 20, true) === ZIP64_EOCD_LOCATOR_SIG) {
      throw new Error('ZIP64 archives are not supported by this PoC.');
    }

    const diskNumber = view.getUint16(eocdOffset + 4, true);
    const cdStartDisk = view.getUint16(eocdOffset + 6, true);
    const entriesOnDisk = view.getUint16(eocdOffset + 8, true);
    const totalEntries = view.getUint16(eocdOffset + 10, true);
    const cdSize = view.getUint32(eocdOffset + 12, true);
    const cdOffset = view.getUint32(eocdOffset + 16, true);

    if (
      diskNumber === 0xffff ||
      cdStartDisk === 0xffff ||
      entriesOnDisk === 0xffff ||
      totalEntries === 0xffff ||
      cdSize === 0xffffffff ||
      cdOffset === 0xffffffff
    ) {
      throw new Error('ZIP64 archives are not supported by this PoC.');
    }

    if (diskNumber !== 0 || cdStartDisk !== 0 || entriesOnDisk !== totalEntries) {
      throw new Error('Multi-disk ZIP archives are not supported.');
    }

    const cdEnd = cdOffset + cdSize;
    if (cdEnd > fileSize) {
      throw new Error('Corrupted ZIP: Central Directory extends past end of file.');
    }

    const entries = [];
    let pos = cdOffset;
    for (let idx = 0; idx < totalEntries; idx++) {
      if (pos + 46 > cdEnd) {
        throw new Error('Corrupted ZIP: truncated Central Directory entry.');
      }
      const sig = view.getUint32(pos, true);
      if (sig === ZIP64_EOCD_SIG) {
        throw new Error('ZIP64 archives are not supported by this PoC.');
      }
      if (sig !== CD_SIG) {
        throw new Error(`Corrupted ZIP: invalid Central Directory signature at offset ${pos}.`);
      }

      const flags = view.getUint16(pos + 8, true);
      const method = view.getUint16(pos + 10, true);
      const entryCrc32 = view.getUint32(pos + 16, true);
      const compressedSize = view.getUint32(pos + 20, true);
      const uncompressedSize = view.getUint32(pos + 24, true);
      const nameLen = view.getUint16(pos + 28, true);
      const extraLen = view.getUint16(pos + 30, true);
      const commentLen = view.getUint16(pos + 32, true);
      const localHeaderOffset = view.getUint32(pos + 42, true);

      if (
        compressedSize === 0xffffffff ||
        uncompressedSize === 0xffffffff ||
        localHeaderOffset === 0xffffffff
      ) {
        throw new Error('ZIP64 entry sizes/offsets are not supported by this PoC.');
      }

      const extraStart = pos + 46 + nameLen;
      const extraEnd = extraStart + extraLen;
      if (extraEnd + commentLen > cdEnd) {
        throw new Error('Corrupted ZIP: Central Directory entry exceeds buffer.');
      }

      let exPos = extraStart;
      while (exPos + 4 <= extraEnd) {
        const headerId = view.getUint16(exPos, true);
        const dataSize = view.getUint16(exPos + 2, true);
        if (headerId === 0x0001) {
          throw new Error('ZIP64 extra field detected; ZIP64 archives are not supported by this PoC.');
        }
        exPos += 4 + dataSize;
      }

      const nameBytes = zipBytes.subarray(pos + 46, pos + 46 + nameLen);
      const isUtf8 = (flags & UTF8_FLAG) !== 0;
      const parsed = parseMemberName(nameBytes, isUtf8);

      if (!parsed.isDirectory && !parsed.startsWithMacOsx) {
        entries.push({
          flags,
          method,
          crc32: entryCrc32,
          compressedSize,
          uncompressedSize,
          localHeaderOffset,
          ...parsed,
        });
      }

      pos = extraEnd + commentLen;
    }

    return entries;
  }

  /**
   * Find the single LU_*.shp layer and its matching components (.shp, .shx, .dbf, .prj, optional .cpg).
   */
  function findLuLayerEntries(entries) {
    const luShpEntries = entries.filter(
      (e) => e.ext === '.shp' && e.stem.toLowerCase().startsWith('lu_')
    );

    if (luShpEntries.length === 0) {
      throw new Error('No .shp file whose basename starts with "LU_" was found in the ZIP.');
    }
    if (luShpEntries.length > 1) {
      const names = luShpEntries.map((e) => e.decodedPath).join(', ');
      throw new Error(
        `Expected exactly 1 .shp file starting with "LU_", but found ${luShpEntries.length}: ${names}`
      );
    }

    const shpEntry = luShpEntries[0];
    const targetStemLower = shpEntry.stem.toLowerCase();
    const wantedExts = ['.shx', '.dbf', '.prj', '.cpg'];
    const result = {
      layerBasename: shpEntry.stem,
      shp: shpEntry,
      shx: null,
      dbf: null,
      prj: null,
      cpg: null,
    };

    for (const ext of wantedExts) {
      const candidates = entries.filter(
        (e) => e.ext === ext && e.stem.toLowerCase() === targetStemLower
      );
      if (candidates.length === 1) {
        result[ext.slice(1)] = candidates[0];
      } else if (candidates.length > 1) {
        const sameDir = candidates.find((c) => c.dirKey === shpEntry.dirKey);
        result[ext.slice(1)] = sameDir || candidates[0];
      }
    }

    const missing = [];
    if (!result.shx) missing.push('.shx');
    if (!result.dbf) missing.push('.dbf');
    if (!result.prj) missing.push('.prj');
    if (missing.length > 0) {
      throw new Error(
        `Layer "${shpEntry.stem}" is missing required component(s): ${missing.join(', ')}`
      );
    }

    return result;
  }

  /**
   * Extract one ZIP entry from zipBytes into a Uint8Array (supports stored=0 and deflate=8).
   */
  async function extractZipEntry(zipBytes, entry) {
    if ((entry.flags & 0x0001) !== 0) {
      throw new Error(`Encrypted ZIP entry "${entry.decodedPath}" is not supported.`);
    }
    if (entry.method !== 0 && entry.method !== 8) {
      throw new Error(
        `Unsupported compression method ${entry.method} for "${entry.decodedPath}". Only stored (0) and deflate (8) are supported.`
      );
    }

    if (entry.localHeaderOffset + 30 > zipBytes.length) {
      throw new Error(`Corrupted ZIP: truncated Local File Header for "${entry.decodedPath}".`);
    }

    const view = new DataView(zipBytes.buffer, zipBytes.byteOffset, zipBytes.byteLength);
    if (view.getUint32(entry.localHeaderOffset, true) !== LFH_SIG) {
      throw new Error(`Corrupted ZIP: invalid Local File Header for "${entry.decodedPath}".`);
    }

    const nameLen = view.getUint16(entry.localHeaderOffset + 26, true);
    const extraLen = view.getUint16(entry.localHeaderOffset + 28, true);
    const dataStart = entry.localHeaderOffset + 30 + nameLen + extraLen;
    const dataEnd = dataStart + entry.compressedSize;
    if (dataEnd > zipBytes.length) {
      throw new Error(`Corrupted ZIP: data for "${entry.decodedPath}" exceeds file size.`);
    }

    const compressed = zipBytes.subarray(dataStart, dataEnd);
    const raw =
      entry.method === 0 ? new Uint8Array(compressed) : await inflateRaw(compressed);

    if (raw.length !== entry.uncompressedSize) {
      throw new Error(
        `Size mismatch extracting "${entry.decodedPath}": expected ${entry.uncompressedSize} bytes, got ${raw.length}.`
      );
    }
    const actualCrc = crc32(raw);
    if (actualCrc !== entry.crc32) {
      throw new Error(
        `CRC-32 mismatch extracting "${entry.decodedPath}": expected 0x${entry.crc32.toString(16)}, got 0x${actualCrc.toString(16)}.`
      );
    }

    return raw;
  }

  /**
   * Build a deterministic ZIP Uint8Array from [{ name: string, data: Uint8Array }].
   * Uses deflate-raw (method 8), CRC32, fixed DOS time 1980-01-01, and UTF-8 flag.
   */
  async function buildZipBytes(files) {
    const localParts = [];
    const cdParts = [];
    let offset = 0;

    for (const item of files) {
      const nameBytes = utf8Encoder.encode(item.name);
      const raw = item.data;
      const rawCrc = crc32(raw);
      const compressed = await deflateRaw(raw);

      const lfh = new Uint8Array(30 + nameBytes.length);
      const lfhView = new DataView(lfh.buffer);
      lfhView.setUint32(0, LFH_SIG, true);
      lfhView.setUint16(4, 20, true);
      lfhView.setUint16(6, UTF8_FLAG, true);
      lfhView.setUint16(8, 8, true);
      lfhView.setUint16(10, FIXED_DOS_TIME, true);
      lfhView.setUint16(12, FIXED_DOS_DATE, true);
      lfhView.setUint32(14, rawCrc, true);
      lfhView.setUint32(18, compressed.length, true);
      lfhView.setUint32(22, raw.length, true);
      lfhView.setUint16(26, nameBytes.length, true);
      lfhView.setUint16(28, 0, true);
      lfh.set(nameBytes, 30);

      const cd = new Uint8Array(46 + nameBytes.length);
      const cdView = new DataView(cd.buffer);
      cdView.setUint32(0, CD_SIG, true);
      cdView.setUint16(4, 20, true);
      cdView.setUint16(6, 20, true);
      cdView.setUint16(8, UTF8_FLAG, true);
      cdView.setUint16(10, 8, true);
      cdView.setUint16(12, FIXED_DOS_TIME, true);
      cdView.setUint16(14, FIXED_DOS_DATE, true);
      cdView.setUint32(16, rawCrc, true);
      cdView.setUint32(20, compressed.length, true);
      cdView.setUint32(24, raw.length, true);
      cdView.setUint16(28, nameBytes.length, true);
      cdView.setUint16(30, 0, true);
      cdView.setUint16(32, 0, true);
      cdView.setUint16(34, 0, true);
      cdView.setUint16(36, 0, true);
      cdView.setUint32(38, 0, true);
      cdView.setUint32(42, offset, true);
      cd.set(nameBytes, 46);

      localParts.push(lfh, compressed);
      cdParts.push(cd);
      offset += lfh.length + compressed.length;
    }

    let cdSize = 0;
    for (const cd of cdParts) cdSize += cd.length;

    const eocd = new Uint8Array(22);
    const eocdView = new DataView(eocd.buffer);
    eocdView.setUint32(0, EOCD_SIG, true);
    eocdView.setUint16(4, 0, true);
    eocdView.setUint16(6, 0, true);
    eocdView.setUint16(8, files.length, true);
    eocdView.setUint16(10, files.length, true);
    eocdView.setUint32(12, cdSize, true);
    eocdView.setUint32(16, offset, true);
    eocdView.setUint16(20, 0, true);

    const totalLen = offset + cdSize + eocd.length;
    const out = new Uint8Array(totalLen);
    let writePos = 0;
    for (const part of localParts) {
      out.set(part, writePos);
      writePos += part.length;
    }
    for (const part of cdParts) {
      out.set(part, writePos);
      writePos += part.length;
    }
    out.set(eocd, writePos);

    return out;
  }

  C21.zip = {
    crc32,
    readZipDirectory,
    findLuLayerEntries,
    extractZipEntry,
    buildZipBytes,
  };
})(globalThis);
