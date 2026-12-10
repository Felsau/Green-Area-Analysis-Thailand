# C31 Province Selection Checklist (Step 2 LDD Overlay)

Select **at least 8 provinces** with LDD parcel data available (plus **Bangkok** as the urban baseline reference), using `c31-canopy-77.csv` from Step 1.
Fill in the province name, `canopy_pct`, LDD year, and **one reason line per province** after inspecting the Step 1 results and LDD inventory.

## 0. Urban Reference Province (1 province)
- [ ] **Bangkok (Bangkok Metropolis)** | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 

## 1. Group A — Near-Threshold Provinces (`canopy_pct` 30%–45%, choose >= 4 provinces)
- [ ] Province A1: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province A2: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province A3: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province A4: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 

## 2. Group B — High-Canopy Plantation Provinces (`canopy_pct` > 45% with substantial rubber / oil palm / orchard, choose >= 4 provinces)
- [ ] Province B1: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province B2: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province B3: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 
- [ ] Province B4: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 

## 3. Additional Provinces (Optional)
- [ ] Province X1: `________________` | `canopy_pct`: `_____%` | LDD year: `____` | LDD file: `________________`
  - Reason: 

## 4. Pre-Run Verification
- [ ] Confirmed Step 1 `c31-canopy-77.csv` passed reference checks (Bangkok ~22.2%, Maha Sarakham ~13.1%).
- [ ] Confirmed WorldCover v200 10 m GeoTIFF and LDD parcel year alignment documented for every selected province.
- [ ] Confirmed LDD `LU_CODE` field name and CRS verified before running `c31_ldd_breakdown.py`.
