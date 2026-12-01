// WGS 84 ellipsoid constants and Transverse Mercator (UTM Zone 47N / 48N)
// Classic script attaching C21.utm to globalThis.

(function (global) {
  const C21 = (global.C21 = global.C21 || {});

  const WGS84_A = 6378137.0;
  const WGS84_F = 1 / 298.257223563;
  const WGS84_E2 = WGS84_F * (2 - WGS84_F);
  const WGS84_EP2 = WGS84_E2 / (1 - WGS84_E2);
  const WGS84_E4 = WGS84_E2 * WGS84_E2;
  const WGS84_E6 = WGS84_E4 * WGS84_E2;

  const E1_SQRT = Math.sqrt(1 - WGS84_E2);
  const E1 = (1 - E1_SQRT) / (1 + E1_SQRT);
  const E1_2 = E1 * E1;
  const E1_3 = E1_2 * E1;
  const E1_4 = E1_3 * E1;

  const UTM_K0 = 0.9996;
  const UTM_FALSE_EASTING = 500000.0;
  const UTM_FALSE_NORTHING = 0.0;
  const DEG_TO_RAD = Math.PI / 180;
  const RAD_TO_DEG = 180 / Math.PI;

  // Meridional arc coefficients (Snyder eq. 3-21)
  const M_C0 = 1 - WGS84_E2 / 4 - (3 * WGS84_E4) / 64 - (5 * WGS84_E6) / 256;
  const M_C2 = (3 * WGS84_E2) / 8 + (3 * WGS84_E4) / 32 + (45 * WGS84_E6) / 1024;
  const M_C4 = (15 * WGS84_E4) / 256 + (45 * WGS84_E6) / 1024;
  const M_C6 = (35 * WGS84_E6) / 3072;

  // Footpoint latitude coefficients (Snyder eq. 3-26)
  const FP_C2 = (3 * E1) / 2 - (27 * E1_3) / 32;
  const FP_C4 = (21 * E1_2) / 16 - (55 * E1_4) / 32;
  const FP_C6 = (151 * E1_3) / 96;
  const FP_C8 = (1097 * E1_4) / 512;

  /**
   * Parse .prj WKT text and return { zone: 47 | 48, centralMeridianDeg: number, label: string }.
   * Accepts only WGS 84 / UTM zone 47N (EPSG:32647) or 48N (EPSG:32648).
   */
  function parsePrjZone(prjText) {
    if (!prjText || !prjText.trim()) {
      throw new Error('.prj file is empty.');
    }

    const hasWgs84 = /WGS[_\s-]*1984|WGS[_\s-]*84|32647|32648/i.test(prjText);
    if (!hasWgs84) {
      throw new Error(
        `Unsupported datum/CRS in .prj (expected WGS 84 / UTM zone 47N or 48N). Got: ${prjText.slice(0, 200)}`
      );
    }

    if (/Indian[_\s-]*1975|Everest/i.test(prjText)) {
      throw new Error(
        'Unsupported datum in .prj (Indian 1975 / Everest is not supported; expected WGS 84).'
      );
    }

    const is47 = /UTM[_\s]+Zone[_\s]+47N|\b32647\b/i.test(prjText);
    const is48 = /UTM[_\s]+Zone[_\s]+48N|\b32648\b/i.test(prjText);

    if (is47 && !is48) {
      return {
        zone: 47,
        centralMeridianDeg: 99,
        label: 'WGS 84 / UTM zone 47N (CM 99°E)',
      };
    }
    if (is48 && !is47) {
      return {
        zone: 48,
        centralMeridianDeg: 105,
        label: 'WGS 84 / UTM zone 48N (CM 105°E)',
      };
    }

    throw new Error(
      `Unsupported projection in .prj (expected UTM Zone 47N/32647 or 48N/32648). Got: ${prjText.slice(0, 200)}`
    );
  }

  /**
   * Inverse Transverse Mercator: UTM (x, y) in metres -> [lonDeg, latDeg] (WGS 84).
   */
  function utmToLonLat(x, y, zone) {
    const lon0 = (zone === 47 ? 99 : 105) * DEG_TO_RAD;
    const m = (y - UTM_FALSE_NORTHING) / UTM_K0;
    const mu = m / (WGS84_A * M_C0);

    const phi1 =
      mu +
      FP_C2 * Math.sin(2 * mu) +
      FP_C4 * Math.sin(4 * mu) +
      FP_C6 * Math.sin(6 * mu) +
      FP_C8 * Math.sin(8 * mu);

    const sinPhi1 = Math.sin(phi1);
    const cosPhi1 = Math.cos(phi1);
    const tanPhi1 = sinPhi1 / cosPhi1;

    const c1 = WGS84_EP2 * cosPhi1 * cosPhi1;
    const t1 = tanPhi1 * tanPhi1;
    const denom = 1 - WGS84_E2 * sinPhi1 * sinPhi1;
    const sqrtDenom = Math.sqrt(denom);
    const n1 = WGS84_A / sqrtDenom;
    const r1 = (WGS84_A * (1 - WGS84_E2)) / (denom * sqrtDenom);

    const d = (x - UTM_FALSE_EASTING) / (n1 * UTM_K0);
    const d2 = d * d;
    const d3 = d2 * d;
    const d4 = d3 * d;
    const d5 = d4 * d;
    const d6 = d5 * d;

    const lat =
      phi1 -
      ((n1 * tanPhi1) / r1) *
        (d2 / 2 -
          ((5 + 3 * t1 + 10 * c1 - 4 * c1 * c1 - 9 * WGS84_EP2) * d4) / 24 +
          ((61 + 90 * t1 + 298 * c1 + 45 * t1 * t1 - 252 * WGS84_EP2 - 3 * c1 * c1) * d6) / 720);

    const lon =
      lon0 +
      (d -
        ((1 + 2 * t1 + c1) * d3) / 6 +
        ((5 - 2 * c1 + 28 * t1 - 3 * c1 * c1 + 8 * WGS84_EP2 + 24 * t1 * t1) * d5) / 120) /
        cosPhi1;

    return [lon * RAD_TO_DEG, lat * RAD_TO_DEG];
  }

  /**
   * Forward Transverse Mercator: [lonDeg, latDeg] (WGS 84) -> [x, y] in UTM metres.
   */
  function lonLatToUtm(lonDeg, latDeg, zone) {
    const lon0 = (zone === 47 ? 99 : 105) * DEG_TO_RAD;
    const lat = latDeg * DEG_TO_RAD;
    const lon = lonDeg * DEG_TO_RAD;

    const sinLat = Math.sin(lat);
    const cosLat = Math.cos(lat);
    const tanLat = sinLat / cosLat;

    const nu = WGS84_A / Math.sqrt(1 - WGS84_E2 * sinLat * sinLat);
    const t = tanLat * tanLat;
    const c = WGS84_EP2 * cosLat * cosLat;
    const a = (lon - lon0) * cosLat;
    const a2 = a * a;
    const a3 = a2 * a;
    const a4 = a3 * a;
    const a5 = a4 * a;
    const a6 = a5 * a;

    const m =
      WGS84_A *
      (M_C0 * lat -
        M_C2 * Math.sin(2 * lat) +
        M_C4 * Math.sin(4 * lat) -
        M_C6 * Math.sin(6 * lat));

    const x =
      UTM_FALSE_EASTING +
      UTM_K0 *
        nu *
        (a +
          ((1 - t + c) * a3) / 6 +
          ((5 - 18 * t + t * t + 72 * c - 58 * WGS84_EP2) * a5) / 120);

    const y =
      UTM_FALSE_NORTHING +
      UTM_K0 *
        (m +
          nu *
            tanLat *
            (a2 / 2 +
              ((5 - t + 9 * c + 4 * c * c) * a4) / 24 +
              ((61 - 58 * t + t * t + 600 * c - 330 * WGS84_EP2) * a6) / 720));

    return [x, y];
  }

  C21.utm = {
    parsePrjZone,
    utmToLonLat,
    lonLatToUtm,
  };
})(globalThis);
