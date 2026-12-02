// Geometry utilities:
// - Shapefile polygon point-on-surface (scanline across y-mid of largest ring, centroid fallback)
// - GeoJSON district point-in-polygon (bbox prefilter + ray casting with holes)
// - Nearest district boundary fallback in UTM metres (forward TM + point-to-segment distance)
// Classic script attaching C21.geom to globalThis (requires C21.utm).

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  /**
   * Compute a representative point on surface in native UTM coordinates for a shapefile polygon record.
   */
  function computeShpRecordSurfacePoint(shpView, contentOffset, numParts, numPoints) {
    if (numParts <= 0 || numPoints <= 0) {
      const xmin = shpView.getFloat64(contentOffset + 4, true);
      const ymin = shpView.getFloat64(contentOffset + 12, true);
      const xmax = shpView.getFloat64(contentOffset + 20, true);
      const ymax = shpView.getFloat64(contentOffset + 28, true);
      return [0.5 * (xmin + xmax), 0.5 * (ymin + ymax)];
    }

    const partsOffset = contentOffset + 44;
    const pointsOffset = partsOffset + 4 * numParts;

    let bestStart = 0;
    let bestCount = 0;
    let bestAbsTwiceArea = -1;
    let bestTwiceArea = 0;
    let bestYmin = 0;
    let bestYmax = 0;

    for (let r = 0; r < numParts; r++) {
      const startPt = shpView.getInt32(partsOffset + r * 4, true);
      const endPt = r + 1 < numParts ? shpView.getInt32(partsOffset + (r + 1) * 4, true) : numPoints;
      const count = endPt - startPt;
      if (count < 3) continue;

      let twiceArea = 0;
      let ymin = Infinity;
      let ymax = -Infinity;

      for (let i = 0; i < count; i++) {
        const j = i + 1 < count ? i + 1 : 0;
        const p1 = pointsOffset + (startPt + i) * 16;
        const p2 = pointsOffset + (startPt + j) * 16;
        const ax = shpView.getFloat64(p1, true);
        const ay = shpView.getFloat64(p1 + 8, true);
        const bx = shpView.getFloat64(p2, true);
        const by = shpView.getFloat64(p2 + 8, true);
        twiceArea += ax * by - bx * ay;
        if (ay < ymin) ymin = ay;
        if (ay > ymax) ymax = ay;
      }

      const absArea = Math.abs(twiceArea);
      if (absArea > bestAbsTwiceArea) {
        bestAbsTwiceArea = absArea;
        bestTwiceArea = twiceArea;
        bestStart = startPt;
        bestCount = count;
        bestYmin = ymin;
        bestYmax = ymax;
      }
    }

    if (bestCount < 3) {
      const x0 = shpView.getFloat64(pointsOffset, true);
      const y0 = shpView.getFloat64(pointsOffset + 8, true);
      return [x0, y0];
    }

    const yMid = 0.5 * (bestYmin + bestYmax);
    const xs = [];

    for (let r = 0; r < numParts; r++) {
      const startPt = shpView.getInt32(partsOffset + r * 4, true);
      const endPt = r + 1 < numParts ? shpView.getInt32(partsOffset + (r + 1) * 4, true) : numPoints;
      const count = endPt - startPt;
      if (count < 2) continue;

      for (let i = 0; i < count; i++) {
        const j = i + 1 < count ? i + 1 : 0;
        const p1 = pointsOffset + (startPt + i) * 16;
        const p2 = pointsOffset + (startPt + j) * 16;
        const ay = shpView.getFloat64(p1 + 8, true);
        const by = shpView.getFloat64(p2 + 8, true);

        if ((ay <= yMid && by > yMid) || (by <= yMid && ay > yMid)) {
          const ax = shpView.getFloat64(p1, true);
          const bx = shpView.getFloat64(p2, true);
          const t = (yMid - ay) / (by - ay);
          xs.push(ax + t * (bx - ax));
        }
      }
    }

    if (xs.length >= 2 && xs.length % 2 === 0) {
      xs.sort((a, b) => a - b);
      let maxWidth = -1;
      let bestMidX = 0;
      for (let k = 0; k < xs.length; k += 2) {
        const w = xs[k + 1] - xs[k];
        if (w > maxWidth) {
          maxWidth = w;
          bestMidX = 0.5 * (xs[k] + xs[k + 1]);
        }
      }
      if (maxWidth > 0) {
        return [bestMidX, yMid];
      }
    }

    if (bestAbsTwiceArea > 1e-12) {
      let cxSum = 0;
      let cySum = 0;
      for (let i = 0; i < bestCount; i++) {
        const j = i + 1 < bestCount ? i + 1 : 0;
        const p1 = pointsOffset + (bestStart + i) * 16;
        const p2 = pointsOffset + (bestStart + j) * 16;
        const ax = shpView.getFloat64(p1, true);
        const ay = shpView.getFloat64(p1 + 8, true);
        const bx = shpView.getFloat64(p2, true);
        const by = shpView.getFloat64(p2 + 8, true);
        const cross = ax * by - bx * ay;
        cxSum += (ax + bx) * cross;
        cySum += (ay + by) * cross;
      }
      const factor = 1 / (3 * bestTwiceArea);
      return [cxSum * factor, cySum * factor];
    }

    let sx = 0;
    let sy = 0;
    for (let i = 0; i < bestCount; i++) {
      const p = pointsOffset + (bestStart + i) * 16;
      sx += shpView.getFloat64(p, true);
      sy += shpView.getFloat64(p + 8, true);
    }
    return [sx / bestCount, sy / bestCount];
  }

  function computeRingLonLatBbox(ring) {
    let minLon = Infinity;
    let minLat = Infinity;
    let maxLon = -Infinity;
    let maxLat = -Infinity;
    for (let i = 0; i < ring.length; i++) {
      const lon = ring[i][0];
      const lat = ring[i][1];
      if (lon < minLon) minLon = lon;
      if (lat < minLat) minLat = lat;
      if (lon > maxLon) maxLon = lon;
      if (lat > maxLat) maxLat = lat;
    }
    return [minLon, minLat, maxLon, maxLat];
  }

  /**
   * Prepare lon/lat parts and UTM parts for a GeoJSON Polygon/MultiPolygon feature.
   */
  function preparePolygonGeometry(geom, zone, label) {
    const lonLatToUtm = C21.utm.lonLatToUtm;
    if (!geom || (geom.type !== 'Polygon' && geom.type !== 'MultiPolygon')) {
      throw new Error(`Unsupported GeoJSON geometry type for "${label}".`);
    }

    const rawPolys = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates;
    const lonLatParts = [];
    const utmParts = [];

    let dMinLon = Infinity;
    let dMinLat = Infinity;
    let dMaxLon = -Infinity;
    let dMaxLat = -Infinity;

    let dMinX = Infinity;
    let dMinY = Infinity;
    let dMaxX = -Infinity;
    let dMaxY = -Infinity;

    for (const rings of rawPolys) {
      if (!rings || rings.length === 0 || rings[0].length < 3) continue;
      const bbox = computeRingLonLatBbox(rings[0]);
      if (bbox[0] < dMinLon) dMinLon = bbox[0];
      if (bbox[1] < dMinLat) dMinLat = bbox[1];
      if (bbox[2] > dMaxLon) dMaxLon = bbox[2];
      if (bbox[3] > dMaxLat) dMaxLat = bbox[3];

      lonLatParts.push({
        bbox,
        outer: rings[0],
        holes: rings.slice(1),
      });

      const utmRings = [];
      let pMinX = Infinity;
      let pMinY = Infinity;
      let pMaxX = -Infinity;
      let pMaxY = -Infinity;

      for (const ring of rings) {
        const flat = new Float64Array(ring.length * 2);
        for (let i = 0; i < ring.length; i++) {
          const [x, y] = lonLatToUtm(ring[i][0], ring[i][1], zone);
          flat[i * 2] = x;
          flat[i * 2 + 1] = y;
          if (x < pMinX) pMinX = x;
          if (y < pMinY) pMinY = y;
          if (x > pMaxX) pMaxX = x;
          if (y > pMaxY) pMaxY = y;
        }
        utmRings.push(flat);
      }

      if (pMinX < dMinX) dMinX = pMinX;
      if (pMinY < dMinY) dMinY = pMinY;
      if (pMaxX > dMaxX) dMaxX = pMaxX;
      if (pMaxY > dMaxY) dMaxY = pMaxY;

      utmParts.push({
        bbox: [pMinX, pMinY, pMaxX, pMaxY],
        rings: utmRings,
      });
    }

    return {
      lonLatBbox: [dMinLon, dMinLat, dMaxLon, dMaxLat],
      lonLatParts,
      utmBbox: [dMinX, dMinY, dMaxX, dMaxY],
      utmParts,
    };
  }

  /**
   * Prepare province districts for fast lon/lat point-in-polygon and UTM boundary distance fallback.
   */
  function prepareProvinceDistricts(features, zone) {
    return features.map((feat) => {
      const props = feat.properties || {};
      const name = String(props.name || '');
      return {
        name,
        nameTh: String(props.name_th || ''),
        province: String(props.province || ''),
        ...preparePolygonGeometry(feat.geometry, zone, `district "${name}"`),
      };
    });
  }

  /**
   * Prepare tambon (sub-district) features for fast lon/lat PIP and UTM boundary distance fallback.
   */
  function prepareTambons(features, zone) {
    return features.map((feat) => {
      const props = feat.properties || {};
      const pcode = String(props.adm3_pcode || '');
      return {
        district: String(props.district || ''),
        adm3_pcode: pcode,
        adm3_name: String(props.adm3_name || ''),
        adm3_name1: String(props.adm3_name1 || ''),
        ...preparePolygonGeometry(feat.geometry, zone, `tambon "${pcode}"`),
      };
    });
  }

  function pointInRingLonLat(lon, lat, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0];
      const yi = ring[i][1];
      const xj = ring[j][0];
      const yj = ring[j][1];
      if ((yi > lat) !== (yj > lat)) {
        const xIntersect = xi + ((lat - yi) * (xj - xi)) / (yj - yi);
        if (lon < xIntersect) {
          inside = !inside;
        }
      }
    }
    return inside;
  }

  /**
   * Find index of district containing (lon, lat) using bbox prefilter + ray casting (holes respected).
   * Returns -1 if no district contains the point.
   */
  function findContainingDistrict(lon, lat, districts) {
    for (let d = 0; d < districts.length; d++) {
      const dist = districts[d];
      const b = dist.lonLatBbox;
      if (lon < b[0] || lon > b[2] || lat < b[1] || lat > b[3]) continue;

      for (let p = 0; p < dist.lonLatParts.length; p++) {
        const part = dist.lonLatParts[p];
        const pb = part.bbox;
        if (lon < pb[0] || lon > pb[2] || lat < pb[1] || lat > pb[3]) continue;

        if (!pointInRingLonLat(lon, lat, part.outer)) continue;

        let inHole = false;
        for (let h = 0; h < part.holes.length; h++) {
          if (pointInRingLonLat(lon, lat, part.holes[h])) {
            inHole = true;
            break;
          }
        }
        if (!inHole) {
          return d;
        }
      }
    }
    return -1;
  }

  function bboxMinDistSq(px, py, bbox) {
    const dx = px < bbox[0] ? bbox[0] - px : px > bbox[2] ? px - bbox[2] : 0;
    const dy = py < bbox[1] ? bbox[1] - py : py > bbox[3] ? py - bbox[3] : 0;
    return dx * dx + dy * dy;
  }

  /**
   * Find index of district whose boundary is nearest to UTM point (px, py) in metres.
   */
  function findNearestDistrictUtm(px, py, districts) {
    let bestIdx = 0;
    let bestDistSq = Infinity;

    for (let d = 0; d < districts.length; d++) {
      const dist = districts[d];
      if (bboxMinDistSq(px, py, dist.utmBbox) >= bestDistSq) continue;

      for (let p = 0; p < dist.utmParts.length; p++) {
        const part = dist.utmParts[p];
        if (bboxMinDistSq(px, py, part.bbox) >= bestDistSq) continue;

        for (let r = 0; r < part.rings.length; r++) {
          const flat = part.rings[r];
          const count = flat.length >>> 1;
          if (count < 2) continue;

          for (let i = 0; i < count; i++) {
            const j = i + 1 < count ? i + 1 : 0;
            const ax = flat[i * 2];
            const ay = flat[i * 2 + 1];
            const bx = flat[j * 2];
            const by = flat[j * 2 + 1];

            const vx = bx - ax;
            const vy = by - ay;
            const lenSq = vx * vx + vy * vy;
            let t = lenSq > 0 ? ((px - ax) * vx + (py - ay) * vy) / lenSq : 0;
            if (t < 0) t = 0;
            else if (t > 1) t = 1;

            const dx = ax + t * vx - px;
            const dy = ay + t * vy - py;
            const dSq = dx * dx + dy * dy;
            if (dSq < bestDistSq) {
              bestDistSq = dSq;
              bestIdx = d;
            }
          }
        }
      }
    }

    return bestIdx;
  }

  C21.geom = {
    computeShpRecordSurfacePoint,
    prepareProvinceDistricts,
    prepareTambons,
    findContainingDistrict,
    findNearestDistrictUtm,
  };
})(globalThis);
