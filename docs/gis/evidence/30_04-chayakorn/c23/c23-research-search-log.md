# Search Log — C23 Research (LULC for Tree Planting / Urban Green Space Site Selection, >=2021)

Accessed date: `2026-12-02`
Target directory: `<gis-w5-work>\r2\c23-research\`

## 1. Web Searches (`search_web`)

| # | Query / Site | Outcome |
|---|---|---|
| 1 | `"tree planting" "site selection" "land use" "land cover" GIS suitability 2021..2026 open access pdf` | Found leads including Reitberger et al. (2024, Munich conference paper, TUHH/ResearchGate), Ankaya et al. (2026, resting areas in protected areas — off-topic), Osei (2024, ResearchGate), Katerini/Greek study (2023, tree crops — agricultural). |
| 2 | `"urban green space" "site selection" "land use" multi-criteria GIS 2022 OR 2023 OR 2024 site:mdpi.com OR site:frontiersin.org OR site:plos.org OR site:springer.com` | Found **Osseni et al. (2023)** (*Land* 12(8), 1553), **Anteneh et al. (2023)** (*Environmental Systems Research* 12:7), **Li et al. (2022)** (*IJERPH* 19(20), 13159, Nanjing F-AHP), plus Hefei (2023) and Nanjing (2024). |
| 3 | `"plantable space" OR "tree planting suitability" "land use" OR "LULC" excluded buildings roads water 2021..2025` | Found **Reinhart et al. (2025)** (*Urban Science* 9(9), 381, Dortmund tree planting potential using Urban Atlas LULC exclusions). |
| 4 | `"urban tree planting" suitability GIS AHP "land use" "land cover" 2021..2025 open access` | General methodology synthesis and links to MDPI, European Scientific Journal, and TUHH. |
| 5 | `"GIS-Based Multi-Criteria Analysis for Selecting Suitable Areas for Urban Green Spaces in Abomey-Calavi" mdpi pdf` | Confirmed DOI `10.3390/land12081553` and MDPI open-access landing page (`https://www.mdpi.com/2073-445X/12/8/1553`). |
| 6 | `"Geospatial assessment of urban green space using multi-criteria decision analysis in Debre Markos" springeropen OR biomedcentral pdf` | Confirmed DOI `10.1186/s40068-023-00291-x` and SpringerOpen access. |
| 7 | `"Urban tree placement analysis: a GIS-based approach for identifying suitable planting locations in Munich" tuhh pdf` | Confirmed Reitberger, Pattnaik, & Lu (2024), 35th Forum Bauinformatik, DOI `10.15480/882.13517`. |
| 8 | `"tree planting" "plantable" "land use" OR "land cover" "excluded" OR "suitable" site:mdpi.com 2021..2025` | Confirmed Dortmund Urban Science 2025 paper explicitly excludes specific Urban Atlas LULC classes. |
| 9 | `"urban tree planting" "site selection" OR "suitability" "land use" site:frontiersin.org OR site:plos.org OR site:springeropen.com 2021..2025` | Broad synthesis; no additional single direct urban LULC-exclusion PDF prioritized over already identified journal articles. |
| 10 | `"A Data-Driven Framework to Identify Tree Planting Potential in Urban Areas" Dortmund mdpi doi pdf` | Confirmed DOI `10.3390/urbansci9090381` and authors (Reinhart, Wolf, Sismanidis, Bechtel, 2025). |
| 11 | `"Site Selection of Urban Parks Based on Fuzzy-Analytic Hierarchy Process" Nanjing mdpi doi pdf` | Confirmed DOI `10.3390/ijerph192013159` (`Li et al., 2022`). Downloaded and inspected; **excluded** (see Section 3). |
| 12 | `"Urban tree placement analysis: a GIS-based approach for identifying suitable planting locations in Munich" site:tore.tuhh.de OR site:mediatum.ub.tum.de OR doi` | Confirmed TUHH Open Research / TUM mediaTUM metadata (`10.15480/882.13517`). |
| 13 | `"plantable" "land use" "tree planting" "suitability" GIS 2021..2025 site:journals.plos.org OR site:springer.com OR site:nature.com` | Found general synthesis (no exact direct match for all 4 keywords together on those three domains in `search_web` summary). |
| 14 | `"plantable" "tree planting" "land use" OR "land cover" site:pmc.ncbi.nlm.nih.gov 2021..2025` | Found nothing directly matching `"plantable"` + tree planting site selection on PMC. |
| 15 | `"urban green space" "site selection" "land use" "AHP" site:pmc.ncbi.nlm.nih.gov OR site:frontiersin.org 2021..2025` | Returned general UGS AHP/MCE synthesis; no superior PDF needed beyond direct journal hits. |

## 2. OpenAlex API & Direct Publisher Retrieval (`api.openalex.org`, `mdpi.com`, `nature.com`, `springeropen.com`, `link.springer.com`)

| # | Query / Endpoint | Outcome |
|---|---|---|
| 16 | `https://www.mdpi.com/2413-885X/9/9/381/pdf` | HTTP 404 (wrong ISSN suffix `885X`). |
| 17 | `https://www.mdpi.com/2073-445X/12/8/1553/pdf` | Downloaded `osseni_2023_abomey_calavi.pdf` (HTTP 200, PDF 1.7). **Included as `C23-03`.** |
| 18 | `https://environmentalsystemsresearch.springeropen.com/counter/pdf/10.1186/s40068-023-00291-x.pdf` | Returned 3 KB HTML wrapper (`<!DOCTYPE...`) because of `.pdf` suffix. |
| 19 | `https://www.mdpi.com/1660-4601/19/20/13159/pdf` | Downloaded `nanjing_2022_fahp.pdf` (HTTP 200, PDF 1.7). Inspected and **excluded** (see Section 3). |
| 20 | `https://doi.org/10.3390/urbansci9090381`, `10.1186/s40068-023-00291-x`, `10.15480/882.13517` (Python `urllib`) | HTTP 403 Forbidden (bot/WAF block on DOI redirect landing pages). |
| 21 | `https://api.openalex.org/works/https://doi.org/10.3390/urbansci9090381` | Resolved exact OA PDF URL `https://www.mdpi.com/2413-8851/9/9/381/pdf?version=1758114275`; downloaded `reinhart_2025_dortmund.pdf`. **Included as `C23-01`.** |
| 22 | `https://api.openalex.org/works/https://doi.org/10.1186/s40068-023-00291-x` | Resolved exact OA PDF URL `https://environmentalsystemsresearch.springeropen.com/counter/pdf/10.1186/s40068-023-00291-x` (no `.pdf`); downloaded `anteneh_2023_debre_markos.pdf`. **Included as `C23-04`.** |
| 23 | `https://api.openalex.org/works/https://doi.org/10.15480/882.13517` | OpenAlex had no direct `pdf_url` (only landing pages on TUM/TUHH). Not pursued further since stronger peer-reviewed journal articles were retrieved. |
| 24 | OpenAlex search: `"tree planting" suitability "land use" GIS` (`publication_year:2021-2026,is_oa:true`) | Returned 10 works including **Yao et al. (2024)** (*Nature Communications*, `10.1038/s41467-024-52785-6`); downloaded `china_2024_nature.pdf` from `https://www.nature.com/articles/s41467-024-52785-6.pdf`. **Included as `C23-02`.** |
| 25 | OpenAlex search: `"plantable" "land use" OR "land cover" tree` (`publication_year:2021-2026,is_oa:true`) | Returned 10 works (mostly ecology/wetland/hantavirus/reviews — none suitable for tree-planting site selection). |
| 26 | OpenAlex search: `"urban green space" suitability "land use" AHP` (`publication_year:2021-2026,is_oa:true`) | Returned 10 works including **Kiberet et al. (2025)** (*Discover Sustainability*, `10.1007/s43621-025-01170-4`); downloaded `gondar_2025_springer.pdf`. |

## 3. Screening & Exclusions

- **Li et al. (2022)** (`10.3390/ijerph192013159`, *Site Selection of Urban Parks Based on Fuzzy-Analytic Hierarchy Process (F-AHP): A Case Study of Nanjing, China*): Inspected full PDF with `pypdf`. Although Table 1 mentions 2018 Chinese land use remote sensing data as an input to InVEST carbon storage estimation, the 13 suitability criteria do **not** use land-use/land-cover classes to include, exclude, or prioritise sites. **Excluded and deleted.**
- **Kiberet et al. (2025)** (`10.1007/s43621-025-01170-4`, *Integrating geospatial technologies and AHP for optimal urban green space development: a case study of Gondar, Ethiopia*): Valid paper using Sentinel-2A LULC (`bare land`, `grassland`, `water bodies`, `built-up`, `cultivated land`), but *Discover Sustainability* PDF pages have no printed page numbers (article number `6:303` only). Excluded in favor of **Anteneh et al. (2023)**, which has explicit printed page numbers (`Page 12 of 21`) and full LULC suitability classifications. **Deleted to keep folder focused on the 4 selected candidates.**
