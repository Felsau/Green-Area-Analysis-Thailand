# C25 Read-Only Code Survey (`green-area-c17`, branch `07_11-chayakorn-c25`)

> **Scope & Purpose**: Read-only survey of LDD outside-area validation (`BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED`), full LDD upload/validation/prepare/publication lifecycle, worker reporting, T0 local migration tooling (`053`/`054` pattern for `055`), test harnesses, and policy documentation.

---

## 1. `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED`, Constants, Report/Details & Storage

### 1.1 Constants & Policy Outcome Definitions (`green-area-backend/gis_worker/ldd_policy.py`)

- **Threshold constants** (`green-area-backend/gis_worker/ldd_policy.py:111-112`):
  ```python
  DATASET_OUTSIDE_SHARE_MAX = 0.01  # area outside the raw boundary / total ...
  DATASET_OUTSIDE_MIN_M2 = 10000.0  # ... and more than 1 ha in absolute terms, else review
  ```
- **Policy summary export** (`green-area-backend/gis_worker/ldd_policy.py:365-370`):
  ```python
  def policy_summary():
      return {'policy_version': POLICY_VERSION, 'area_method': AREA_METHOD, 'geometry_policy': GEOMETRY_POLICY,
              'boundary_policy': BOUNDARY_POLICY, 'code_policy': CODE_POLICY,
              'boundary_minor_m': BOUNDARY_MINOR_M, 'boundary_review_m': BOUNDARY_REVIEW_M,
              'boundary_review_part_max': BOUNDARY_REVIEW_PART_MAX, 'dataset_outside_share_max': DATASET_OUTSIDE_SHARE_MAX,
              'dataset_outside_min_m2': DATASET_OUTSIDE_MIN_M2, 'repair_method': 'shapely.make_valid(method=structure)',
  ```
- **Error classification & `outcome()`** (`green-area-backend/gis_worker/ldd_policy.py:127-129, 141-150`):
  ```python
  REVIEW = frozenset({'UNKNOWN_CODE_REVIEW_REQUIRED', 'BOUNDARY_OUTSIDE_REVIEW_REQUIRED',
                      'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED', 'AREA_DECLARED_MISMATCH_REVIEW_REQUIRED',
                      'GEOMETRY_REPAIR_LIMIT_REVIEW_REQUIRED'})
  ...
  def outcome(errors, warnings):
      """Accepted / Accepted with Warnings / Review Required / Rejected."""
      codes = set(errors)
      if codes - REVIEW:
          return 'rejected'
      if codes:
          return 'review_required'
      if set(warnings) & MINOR:
          return 'accepted_with_warnings'
      return 'accepted'
  ```

### 1.2 Computation in `assess()` (`green-area-backend/gis_worker/ldd_provider.py`)

1. **Per-feature accumulation of `outside_area_m2` and `total_area_m2`**:
   - Initialization in `details` (`green-area-backend/gis_worker/ldd_provider.py:399-400`):
     ```python
     'repairs': [], 'unknown_samples': {}, 'boundary': {'minor': 0, 'review': 0, 'fatal': 0,
     'outside_area_m2': 0.0}, 'features': [] if collect else None,
     ```
   - Per-feature boundary check (`green-area-backend/gis_worker/ldd_provider.py:539-554`):
     ```python
     exact, minor, review = zone(metric)
     inside = exact.covers(projected)
     tier = None
     if not inside:
         within_minor = minor.covers(projected)
         within_review = within_minor or review.covers(projected)
         beyond = 0.0 if within_minor else projected.difference(minor).area / area
         tier = policy.boundary_tier(False, within_minor, within_review, beyond)
         details['boundary']['outside_area_m2'] += projected.difference(exact).area
     ```
   - Total area accumulation (`green-area-backend/gis_worker/ldd_provider.py:573-574`):
     ```python
     stats['total_area_m2'] += area
     require(stats['total_area_m2'] <= 1e12, 'AREA_LIMIT')
     ```

2. **Dataset-level check after the feature loop** (`green-area-backend/gis_worker/ldd_provider.py:604-612`):
   ```python
   total = stats['total_area_m2']
   outside = details['boundary']['outside_area_m2']
   if total > 0 and outside > total * policy.DATASET_OUTSIDE_SHARE_MAX and outside > policy.DATASET_OUTSIDE_MIN_M2:
       error('BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED')
   if policy.repair_limit_exceeded(warnings.get('GEOMETRY_REPAIRED', 0), stats['feature_count'], repaired_change, total):
       error('GEOMETRY_REPAIR_LIMIT_REVIEW_REQUIRED')
   if not stats['geometry_error_count'] and not (set(errors) & {'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED',
           'GEOMETRY_REPAIR_LIMIT_REVIEW_REQUIRED'}):
       report['checks'].extend(('geometry', 'province_bounds'))
   ```
   - Note: When `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED` is added via `error(...)`, `errors` is non-empty, so `report['valid'] = not errors` (`ldd_provider.py:634`) becomes `False`, `report['error_code']` (`ldd_provider.py:635`) becomes `'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'` (if no fatal error precedes it — `sorted(errors.items(), key=lambda item: item[0] in policy.REVIEW)` at line 623 puts fatal errors first), `details['outcome']` becomes `'review_required'` (assuming no fatal errors), and `'geometry'` / `'province_bounds'` are omitted from `report['checks']`.

### 1.3 Report / Details / `audit_summary` Contents & Storage

- **Base report (`report`)**:
  - `report['statistics']` initialized in `report_failure()` (`green-area-backend/gis_worker/ldd_provider.py:107-109`):
    ```python
    'statistics': {'feature_count': 0, 'total_area_m2': 0, 'unknown_area_m2': 0,
                   'unknown_code_count': 0, 'composite_feature_count': 0,
                   'geometry_error_count': 0, 'area_by_main_m2': {k: 0 for k in 'UAFWM'}},
    ```
    Notice `statistics.total_area_m2` is in `report['statistics']`, whereas `outside_area_m2` is **not** in `report['statistics']`; it is in `details['boundary']['outside_area_m2']` and exported into `audit['boundary']['outside_area_m2']`.
- **`audit_summary(details, repairs_total)` & `validate()`** (`green-area-backend/gis_worker/ldd_provider.py:358-381`):
  ```python
  def audit_summary(details, repairs_total):
      """Closed, bounded projection of ``details`` for the stored report (migration 050)."""
      repair_keys = ('feature', 'reason', 'area_before_m2', 'area_after_m2', 'type_before', 'type_after')
      return {'policy_version': details['policy']['policy_version'], 'outcome': details['outcome'],
              'field_profile': details['field_profile'], 'field_mapping': details['field_mapping'],
              'declared_area_units': details['declared_area_units'],
              'feature_outcomes': dict(details['feature_outcomes']),
              'boundary': {'minor': details['boundary']['minor'], 'review': details['boundary']['review'],
                           'fatal': details['boundary']['fatal'],
                           'outside_area_m2': round(details['boundary']['outside_area_m2'], 3)},
              'unknown_samples': [{**entry, 'area_m2': round(entry['area_m2'], 3)}
                                  for entry in details['unknown_samples'].values()][:AUDIT_MAX_SAMPLES],
              'repairs': [{key: repair[key] for key in repair_keys} for repair in details['repairs'][:AUDIT_MAX_REPAIRS]],
              'repairs_total': repairs_total}

  def validate(request, *, storage_root=STORAGE_ROOT):
      report, details = assess(request, storage_root=storage_root)
      if report.get('error_code') in ('NATIVE_MEMORY_LIMIT', 'NATIVE_OUTPUT_LIMIT', 'NATIVE_PROCESS_FAILED'):
          return report
      repairs_total = next((w['count'] for w in report['warnings'] if w['code'] == 'GEOMETRY_REPAIRED'), len(details['repairs']))
      audited = {**report, 'audit': audit_summary(details, repairs_total)}
      return audited if len(json.dumps(audited, allow_nan=False).encode()) <= 16384 else report
  ```
  - **Important edge case**: If `audited` exceeds 16,384 bytes (`ldd_provider.py:381`), `validate()` falls back to `report` without `'audit'`, meaning `outside_area_m2` would not be persisted in DB if `audit` is dropped.

- **Where the report is stored in PostgreSQL**:
  - Received by `public.gis_ldd_worker(p_action text, p_payload jsonb DEFAULT '{}')` (`034_ldd_upload.sql:771-780`) -> delegates to `gis.queue_protocol_kind(p_action, p_payload, 'ldd')` (latest definition in `green-area-backend/migrations/048_gis_gee_dashboard_processing.sql:342-540`).
  - Inside `gis.queue_protocol_kind`:
    1. Validates report via `PERFORM gis.validate_ldd_report(report_value, e, j);` (`048_gis_gee_dashboard_processing.sql:481`).
    2. **Always** writes `report_value` (including `audit` when present, whether `valid=true` or `valid=false`) to **`gis.attempts.validation_report`** (`048_gis_gee_dashboard_processing.sql:487`):
       ```sql
       UPDATE gis.attempts SET validation_report=report_value WHERE job_id=j.id AND attempt_no=j.attempt_count AND lease_token=token;
       ```
    3. **Only when `p_action='complete' AND report_value->'valid'='true'::jsonb`**, inserts `report_value` into **`gis.results.report`** and links `gis.editions.validated_result_id = rid` (`048_gis_gee_dashboard_processing.sql:500-507`):
       ```sql
       INSERT INTO gis.results(job_id,edition_id,input_revision,input_hash,validator_version,attempt_no,lease_token,valid,report,provider)
         VALUES(j.id,e.id,j.input_revision,j.input_hash,j.validator_version,j.attempt_count,token,true,report_value, ... 'local_ldd' ...) RETURNING id INTO rid;
       UPDATE gis.editions SET state='validated',validated_result_id=rid WHERE id=e.id;
       ```
    4. When `valid=false` (including `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED`), `p_action='complete'` falls through to `code := 'invalid_data'` (`048:518`), marks `gis.attempts.state='failed'`, `gis.jobs.state='failed'`, and resets `gis.editions.state='draft'` (`048:526-532`) — no row is inserted into `gis.results`.

---

## 2. Full LDD Upload Lifecycle, Schema, SQL Functions & Grouping

### 2.1 How an LDD Upload Is Created (API -> Service -> Storage -> SQL)

1. **Dataset creation** (if not existing): `POST /gis/datasets` (`green-area-backend/routers/gis.py:100-102`) -> `gis_command(..., 'create_dataset', ...)`, with `kind='ldd_shapefile', purpose='landuse', month=0` (`gis_schemas.py:109-110`).
2. **Upload endpoint**: `POST /gis/datasets/{dataset_id}/ldd-uploads` (`green-area-backend/routers/gis.py:205-235`):
   - Query params (`LddUploadQuery` in `green-area-backend/gis_schemas.py:182-186`): `expected_revision`, `crs` (`EPSG:32647`|`EPSG:32648`|`EPSG:4326`), `encoding` (`auto`|`utf-8`|`cp874`|`tis-620`), `source_label` (`SourceLabel`, added for migration `049`).
   - Reads dataset via `service.read(actor, 'dataset', ...)` (`routers/gis.py:210`), verifies `kind=='ldd_shapefile'`, `purpose=='landuse'`, `month==0`, and `revision == query.expected_revision` (`routers/gis.py:211-214`).
   - Streams ZIP bytes into `LocalLddStore.receive(...)` (`routers/gis.py:229`, implemented in `green-area-backend/gis_ldd_storage.py`), running `preflight_zip()` (member limits, `policy.BLOCKED_SUFFIXES`, nested archive check) and sealing content-addressed `<sha256>.zip` (0o444).
   - Computes deterministic `upload_id = uuid5(UUID('3ab9bdd7-4f76-42d8-a092-b3bb55154187'), f'{actor}:{dataset_id}:{key}')` (`routers/gis.py:232`).
   - Calls `service.ldd_command(actor, key, 'upload', ...)` (`routers/gis.py:233-235` -> `gis_service.py:148-149, 173-180`), which calls RPC `public.gis_ldd_command`.
3. **Upload SQL command**: `gis.ldd_command` (`034_ldd_upload.sql:157-205`, wrapped by `049_gis_upload_declarations_geotiff_bands.sql:74-84`):
   - `049:75-84` strips `'source_label'`, calls `u049_previous_ldd_command`, then calls `gis.upload_declare(edition, p_payload->'source_label', NULL, p_actor)` to insert into `gis.upload_declarations`.
   - `034:189-203` deduplicates on `(dataset_id, sha256, crs, encoding)`: if not found, builds `manifest_value := gis.ldd_manifest(new_upload)`, inserts a new `gis.editions` row (`state='draft'`), and inserts a new `gis.ldd_uploads` row.
4. **Validation job enqueue**: `POST /gis/editions/{edition_id}/validation-jobs` (`routers/gis.py:140-142`) -> `gis_command` (`034_ldd_upload.sql:672-687`) -> routes to `gis.ldd_command(..., 'enqueue', ...)` (`034_ldd_upload.sql:212-243`), inserting `gis.jobs(kind='validate_ldd_edition', validator_version='ldd-local-v1', state='queued')` and setting `gis.editions.state='validating'`.
5. **Worker claim/complete**: `LddWorker` calls `public.gis_ldd_worker` -> `gis.queue_protocol_kind(..., 'ldd')` (`048:342-540`).
6. **Prepare & Verify** (only if `valid=true` / `e.state='validated'`):
   - `POST /gis/editions/{edition_id}/prepare-jobs` (`routers/ldd_prepare.py`) -> `gis_ldd_prepare_command` (`038_gis_ldd_prepare.sql:146-194`), which checks `gis.publication_validation(e.id)` and inserts into `gis.ldd_prepare_requests` (trigger `gis.ldd_prepare_method` in `052_gis_ldd_prepare_publication_v2.sql:31-40` sets `method_version` to `'ldd-geometry-area-v2'` if validation report warnings contain `{"code":"LDD_POLICY_V2"}`, else `'ldd-source-area-v1'`).
   - `POST /gis/editions/{edition_id}/prepare-verification` (`routers/ldd_prepare.py`) -> `gis.ldd_verify_complete` (`052_gis_ldd_prepare_publication_v2.sql:86-142`), registering `gis.publication_artifacts` (`ldd_geometry`, `ldd_summary`) and `gis.ldd_prepare_certificates`.
7. **Publication (Activate/Rollback/Withdraw)**:
   - `POST /gis/datasets/{dataset_id}/ldd-publication/{activation|rollback|withdrawal}` (`routers/ldd_publication.py:69-79`) -> `gis.ldd_publication_command` (`052_gis_ldd_prepare_publication_v2.sql:166-263`), checking `gis.eligible(target.id, d.id)` and `gis.publication_ready(target.id, d.id)`, then updating `gis.datasets.active_edition_id`.

### 2.2 Relevant Database Tables & Columns

- **`gis.datasets`** (`027_gis_foundation.sql:103-116`):
  `id` (`uuid PK`), `province` (`text FK public.provinces(name_en)`), `data_year` (`integer 1980..2200`), `month` (`integer 0..12`), `kind` (`text`), `purpose` (`text`), `title` (`text`), `revision` (`integer DEFAULT 1`), `active_edition_id` (`uuid`, composite FK `(active_edition_id, id) REFERENCES gis.editions(id, dataset_id)`), `created_by` (`uuid`), `created_at` (`timestamptz`).
  Constraints: `CHECK((kind='ldd_shapefile' AND purpose='landuse' AND month=0) OR (kind='geotiff' AND purpose IN ('ndvi','lst')))`, `UNIQUE(province,data_year,month,kind,purpose)`.
- **`gis.editions`** (`027_gis_foundation.sql:117-128`, FK added in `028_gis_queue.sql:41`):
  `id` (`uuid PK`), `dataset_id` (`uuid FK gis.datasets(id)`), `cloned_from_id` (`uuid FK gis.editions(id)`), `state` (`text` `'draft'|'validating'|'validated'|'withdrawn'`), `input_revision` (`integer DEFAULT 1`), `manifest` (`jsonb`), `input_hash` (`text`), `validated_result_id` (`uuid`, composite FK `(validated_result_id, id) REFERENCES gis.results(id, edition_id)`), `created_by` (`uuid`), `created_at` (`timestamptz`).
- **`gis.ldd_uploads`** (`034_ldd_upload.sql:18-29`):
  `id` (`uuid PK`), `dataset_id` (`uuid NOT NULL REFERENCES gis.datasets(id)`), `edition_id` (`uuid NOT NULL UNIQUE`), `sha256` (`text NOT NULL`), `byte_size` (`bigint NOT NULL CHECK(1..20971520)`), `crs` (`text NOT NULL` `'EPSG:32647'|'EPSG:32648'|'EPSG:4326'`), `encoding` (`text NOT NULL` `'auto'|'utf-8'|'cp874'|'tis-620'`), `uploaded_by` (`uuid`), `created_at` (`timestamptz`).
  Constraints: `FOREIGN KEY(edition_id,dataset_id) REFERENCES gis.editions(id,dataset_id)`, `UNIQUE(dataset_id,sha256,crs,encoding)`.
- **`gis.upload_declarations`** (`049_gis_upload_declarations_geotiff_bands.sql:22-27`):
  `edition_id` (`uuid PK REFERENCES gis.editions(id)`), `source_label` (`text NOT NULL`), `acquisition_date` (`date`), `declared_by` (`uuid`), `created_at` (`timestamptz`).
- **`gis.jobs`** (`028_gis_queue.sql:4-21`, constraints expanded in `034:35-38`, `038:16-21`, etc.):
  `id`, `edition_id`, `parent_job_id`, `kind` (`validate_ldd_edition`, `prepare_ldd_edition`, etc.), `input_revision`, `input_hash`, `validator_version` (`ldd-local-v1`, `ldd-prepare-v1`, etc.), `state` (`queued`|`running`|`succeeded`|`failed`), `attempt_count` (`0..3`), `available_at`, `worker_id`, `lease_token`, `lease_until`, `progress`, `error_code` (`invalid_data`|`transient`|`attempts_exhausted`), `requested_by`, `created_at`, `finished_at`.
- **`gis.attempts`** (`028_gis_queue.sql:25-31`, `validation_report` column added in `031_gis_native_v2.sql`):
  `id`, `job_id`, `attempt_no`, `worker_id`, `lease_token`, `state` (`running`|`succeeded`|`failed`|`expired`), `progress`, `error_code`, `started_at`, `finished_at`, `validation_report` (`jsonb`).
- **`gis.results`** (`028_gis_queue.sql:32-40`, `provider` expanded in `034:39-40`, `038:22-24`):
  `id`, `job_id` (`UNIQUE`), `edition_id`, `input_revision`, `input_hash`, `validator_version`, `attempt_no`, `lease_token`, `provider` (`local_ldd`, `local_ldd_prepare`, etc.), `valid` (`boolean CHECK(valid)`), `report` (`jsonb`), `created_at`.
- **Preparation & publication tables**:
  - `gis.publication_artifacts` (`037_gis_publication_foundation.sql:21-42`): `id`, `dataset_id`, `edition_id`, `validation_result_id`, `input_revision`, `input_hash`, `source_sha256`, `artifact_kind` (`ldd_geometry`|`ldd_summary`, ...), `artifact_sha256`, `byte_size`, `method_version`, `coverage_level`, `coverage_province`, `verification_state`, `object_key` (generated), `registered_by`, `created_at`. `UNIQUE(edition_id,artifact_kind,method_version)`.
  - `gis.ldd_prepare_requests` (`038_gis_ldd_prepare.sql:61-66`, constraint updated in `052:25-27`): `job_id` (`PK`), `edition_id`, `validation_result_id`, `method_version` (`ldd-source-area-v1`|`ldd-geometry-area-v2`).
  - `gis.ldd_prepare_certificates` (`038_gis_ldd_prepare.sql:67-77`): `id`, `job_id` (`UNIQUE`), `edition_id`, `validation_result_id`, `geometry_artifact_id`, `summary_artifact_id`, `verifier_version`, `coverage_mode`, `verified_at`.
  - `gis.ldd_prepare_revocations` (`038_gis_ldd_prepare.sql:78-81`): `certificate_id` (`PK`), `reason`, `created_at`.

### 2.3 SQL Function Recording Validation Results & Functions Reading It

- **Recording RPC & internal function**:
  - Entrypoint: `public.gis_ldd_worker(p_action text, p_payload jsonb DEFAULT '{}') RETURNS jsonb` (`034_ldd_upload.sql:771-780`) -> calls `gis.queue_protocol_kind(p_action, p_payload||jsonb_build_object('worker_id',subject), 'ldd')`.
  - Latest `gis.queue_protocol_kind(p_action text, p_payload jsonb, p_protocol text) RETURNS jsonb`: `048_gis_gee_dashboard_processing.sql:342-540` (validation lines 481-537).
  - Report validator chain called at `048:481`:
    `gis.validate_ldd_report(p_report jsonb, p_edition gis.editions, p_job gis.jobs) RETURNS void`:
    - `054_gis_ldd_boundary_asset_v3.sql:24-33` (admits `boundary_sha256 = 'f08e0a55...'`, translates to `053` hash) ->
    - `gis.u054_previous_validate_ldd_report` (`053_gis_ldd_boundary_asset_v2.sql:23-32`, admits `49473e7e...`, translates to `051` hash) ->
    - `gis.u053_previous_validate_ldd_report` (`051_gis_ldd_boundary_asset.sql:22-31`, admits `1b6cf62b...`, translates to `034` GADM hash) ->
    - `gis.u051_previous_validate_ldd_report` (`050_gis_ldd_report_audit.sql:89-94`, strips `'audit'`, calls `u050_previous_validate_ldd_report` and `gis.validate_ldd_audit(p_report->'audit', p_report)` at `050:18-85`) ->
    - `gis.u050_previous_validate_ldd_report` (`034_ldd_upload.sql:78-155`, base report checks & `GIS_LDD_SCIENTIFIC_INVARIANT`).
- **Functions reading the validation result to decide accept/review/usability**:
  1. `gis.validate_ldd_report` (`034:142-154`) + `gis.validate_ldd_audit` (`050:21, 75-84`):
     - `034:142-154`: if `valid=true`, requires all 10 `checks`, `errors=[]`, `error_code IS NULL`, `unknown_code_count=0`, `geometry_error_count=0`, `area_by_main_m2` sum within tolerance of `total_area_m2`.
     - `050:21, 75-84`: checks `audit.outcome` agrees with `valid` and if `outcome='review_required'`, every error code must be in `review_codes` (which includes `'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'`).
  2. `gis.queue_protocol_kind` (`048:500-537`): only `valid=true` inserts into `gis.results` and sets `gis.editions.state='validated', validated_result_id=rid`; `valid=false` (including review_required) marks `jobs.state='failed', error_code='invalid_data'` and resets `editions.state='draft'`.
  3. `gis.check_ldd_catalog()` (`038_gis_ldd_prepare.sql:278-318`): deferred constraint trigger re-validating `attempts.validation_report` / `results.report` via `gis.validate_ldd_report`.
  4. `gis.eligible(p_edition uuid, p_dataset uuid)` (`034_ldd_upload.sql:694-707`, wrapped in `048:82-86`): requires `e.state='validated'`, `r.id=e.validated_result_id`, `r.valid=true`, `j.state='succeeded'`.
  5. `gis.publication_validation(p_edition uuid)` (`038_gis_ldd_prepare.sql:320-364`, wrapped in `049:389-393`): requires `e.state='validated'`, `e.validated_result_id=r.id`, `r.valid=true`, `r.report->'valid'='true'::jsonb`, and calls `gis.validate_ldd_report(r.report, e, j)`. Used by `gis.ldd_prepare_command`, `gis.ldd_prepare_worker`, `gis.ldd_verify_complete`, `gis.publication_status`, `gis.publication_ready`, and `gis.ldd_published_packet`.
  6. `gis.ldd_prepare_method()` (`052_gis_ldd_prepare_publication_v2.sql:31-39`): reads `r.report->'warnings'` to assign `ldd-geometry-area-v2` vs `ldd-source-area-v1`.
  7. `gis.api_read_row` (`034_ldd_upload.sql:709-721`): returns `validation_report` for `attempts` and `report` for `result` (`local_ldd`).

### 2.4 Grouping Several Uploads for One Province/Year?

**No grouping mechanism exists today.**
- `gis.datasets` allows **at most one** LDD dataset per `(province, data_year)` (`UNIQUE(province,data_year,month,kind,purpose)` with `month=0, kind='ldd_shapefile', purpose='landuse'`, `027_gis_foundation.sql:114-116`) and has a single `active_edition_id` pointer (`027:111`).
- Each uploaded ZIP creates an independent `gis.editions` row + 1:1 `gis.ldd_uploads` row (`edition_id UNIQUE`, `UNIQUE(dataset_id,sha256,crs,encoding)` at `034_ldd_upload.sql:21, 29`), gets its own `validate_ldd_edition` job, its own `prepare_ldd_edition` job, and its own `ldd_geometry` / `ldd_summary` artifacts (`UNIQUE(edition_id,artifact_kind,method_version)` at `037:42`).
- Neither `batch`, `set`, nor multi-file/multi-edition aggregation exists in `migrations/` or `routers/`.

---

## 3. Worker Reporting & Request Propagation (`province`, `data_year`)

### 3.1 How `province` and `data_year` Are Carried Into `check_request`

1. **SQL `claim`** (`048_gis_gee_dashboard_processing.sql:382-386, 408-409`):
   ```sql
   IF p_protocol='ldd' THEN
     SELECT * INTO u FROM gis.ldd_uploads WHERE edition_id=e.id;
     SELECT * INTO ldd_dataset FROM gis.datasets WHERE id=e.dataset_id;
     report_value:=report_value||gis.ldd_upload_row(u)||jsonb_build_object('province',ldd_dataset.province,'data_year',ldd_dataset.data_year);
   END IF;
   ...
   RETURN jsonb_build_object('job',report_value||jsonb_build_object('id',j.id,'dataset_id',e.dataset_id,
     'kind',j.kind,'attempt_number',j.attempt_count));
   ```
2. **`LddWorker.build_native_request(job)`** (`green-area-backend/gis_worker/ldd_worker.py:34-37`):
   ```python
   def build_native_request(self, job):
       request = {k: job[k] for k in ('upload_id', 'manifest', 'input_hash', 'input_revision',
           'attempt_number', 'province', 'data_year', 'encoding')}
       return check_request(request)
   ```
3. **`check_request(value)`** (`green-area-backend/gis_worker/ldd_provider.py:69-94`):
   - Strictly checks exact top-level key set (`ldd_provider.py:70-72`):
     `{'upload_id', 'manifest', 'input_hash', 'input_revision', 'attempt_number', 'province', 'data_year', 'encoding'}`
   - Validates `data_year` (`int` in `1980..2200`, line 91) and `province` (`str` length `1..120`, line 92).

### 3.2 How the Worker Executes & Reports Results Back

1. **`GisWorker._execute_native()`** (`green-area-backend/gis_worker/worker.py:91-117`) spawns `ldd_child.py` (`ldd_worker.py:17`, `worker.py:96`) in an isolated process (`python3 -I -B`) with JSON `request` on `stdin`, capped stdout (16,384 bytes, `worker.py:107-108`).
2. **`ldd_child.py:main()`** (`green-area-backend/gis_worker/ldd_child.py:10-42`) applies `resource.setrlimit` (`RLIMIT_AS=512 MiB`, `RLIMIT_CPU=20s`, `RLIMIT_NOFILE=64`, `RLIMIT_FSIZE=16384`, `RLIMIT_CORE=0`), disables GDAL/PROJ network env vars, parses `check_request(json.loads(raw))`, calls `validate(request)` (`ldd_provider.py:374-381`), and writes compact JSON to `stdout`.
3. **`GisWorker.process_job()`** (`green-area-backend/gis_worker/worker.py:118-136`):
   - Runs a background `heartbeat` thread every 5s (`worker.py:123-129`).
   - Checks `report.get('error_code') in INFRA` (`worker.py:20, 134`):
     - If in `INFRA` (`TRANSIENT_SYNTHETIC`, `NATIVE_TIMEOUT`, `NATIVE_MEMORY_LIMIT`, `NATIVE_PROCESS_FAILED`, `WORKER_SHUTDOWN`, `NATIVE_OUTPUT_LIMIT`), calls `self.call('fail', {**lease, 'error_code': 'transient', 'report': report})`.
     - Otherwise (including `valid=False` with `BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED`), calls `self.call('complete', {**lease, 'report': report})`.
4. **`LddWorker.call()`** (`green-area-backend/gis_worker/ldd_worker.py:30-32`) checks `self.readiness()` (`gis_ldd_readiness`) and POSTs to `/rest/v1/rpc/gis_ldd_worker` via `LocalWorkerClient.call()` (`worker.py:62-69`). Note `LocalWorkerClient._request()` enforces a 65,536-byte JSON payload limit (`worker.py:51`).

---

## 4. Local T0 Tooling for Migrations 053/054 (Pattern for Migration 055)

### 4.1 Files & Pattern (`dev/gis_local/`)

- **Runners**: `dev/gis_local/upload_053_local.py` and `dev/gis_local/upload_054_local.py` subclass `DashboardLocal` from `dev/gis_local/gee_dashboard_local.py` (`upload_054_local.py:20-21, 31`).
- **Lifecycle probes**: `dev/gis_local/upload_053_lifecycle.sql` and `dev/gis_local/upload_054_lifecycle.sql` run a full synthetic LDD dataset -> upload -> enqueue -> claim -> `validate_ldd_report` (positive + negative cases) -> `queue_protocol_kind('complete', ...)` -> ACL checks inside a transaction that ends with `SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;` (`upload_054_local.py:57`).
- **Two-phase probe -> migrate flow** (`upload_054_local.py:37-76`):
  - `run_054(probe=True)` checks `self.proof(allow=(53,))` (both DBs `postgres` & `gis_t1_upgrade` must have ledger `27..53` matching file SHA256s and `activation_enabled = false`, via `gee_dashboard_local.py:68-81`), executes `BEGIN; ... set_config('gis.runtime_instance', ...); set_config('gis.baseline_fingerprint', ...); <MIGRATION>; INSERT INTO gis.schema_migrations(version,sha256)...` followed in probe mode by `_prelude(db) + LIFECYCLE + "SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;"`, and writes `<runtime-dir>/upload-054/probe.json`:
    ```python
    record = {'sha256': sha, 'lifecycle_sha256': digest(LIFECYCLE), 'runtime_instance': self.db.instance, 'databases': results}
    (self.output / ('probe.json' if probe else 'migration-054.json')).write_text(json.dumps(record, indent=2), encoding='utf-8')
    ```
  - `migrate_054(approval)` verifies:
    1. Approval JSON equals exact `{'approval': APPROVAL, 'migration_sha256': sha}` (`upload_054_local.py:68-70`).
    2. Matching `<runtime-dir>/upload-054/probe.json` exists with matching `sha256`, `lifecycle_sha256`, `runtime_instance`, and `databases == {'postgres': 'rolled_back_lifecycle', 'gis_t1_upgrade': 'rolled_back_lifecycle'}` (`upload_054_local.py:71-75`).
    3. Re-runs with `probe=False` (`COMMIT;` instead of `ROLLBACK;`) and writes `migration-054.json`.

### 4.2 Approval JSON Format

Example (`dev/gis_local/t0-rebuild/upload-054-approval.json:1`):
```json
{"approval": "local_apply_054_after_rollback_probe", "migration_sha256": "288a38b77419fd363149cbfdbadca42acc9ba9912ef428d772aa017e15723862"}
```
- `dev/gis_local/t0-rebuild/README.md:213`:
  > ไฟล์อนุมัติมีแค่ `{"approval": "local_apply_0xx_after_rollback_probe", "migration_sha256": "<sha ของไฟล์ migration>"}` ตัวรันเทียบแบบตรงตัว

### 4.3 Commands for Probing & Migrating a New Migration `055`

Following `dev/gis_local/t0-rebuild/README.md:196-210` (for `054` -> equivalent for `055` with `upload_055_local.py`, `upload_055_lifecycle.sql`, and `upload-055-approval.json`):
```powershell
$py = 'green-area-backend\.venv\Scripts\python.exe'
& $py -I -B dev\gis_local\upload_055_local.py probe --runtime-dir $rt
& $py -I -B dev\gis_local\upload_055_local.py migrate --runtime-dir $rt --approval dev\gis_local\t0-rebuild\upload-055-approval.json
```
And read-only ledger/readiness verification (`dev/gis_local/t0-rebuild/README.md:229-234`):
```powershell
$sql = "BEGIN READ ONLY; SET LOCAL ROLE service_role; SELECT r->>'database_name' AS db, r->>'cluster_name' AS cluster_name, r->>'mode' AS mode, r->>'activation_enabled' AS activation_enabled, jsonb_array_length(r->'migration_versions') AS n_migrations FROM public.gis_readiness() r; ROLLBACK;"
$ver = "BEGIN READ ONLY; SELECT 'installed migrations (' || count(*) || '): ' || string_agg(version::text, ',' ORDER BY version) FROM gis.schema_migrations; ROLLBACK;"
```
Note from `dev/gis_local/t0-rebuild/README.md:22, 38-44`: all migration `.sql` files must use **LF** line endings (`.gitattributes` sets `-text`), and if a migration changes, the approval file must never be hand-edited without re-probing.

### 4.4 The `gis-unlock` Branch Guard

`BoundaryV3Local` (`upload_054_local.py:31`) inherits from `DashboardLocal` (`gee_dashboard_local.py:62`) -> `GenuineLocal` (`gee_genuine_local.py:25`) -> ... -> `remediation_local.Local` (`dev/gis_worker/remediation_local.py:31`).
In `remediation_local.Local.__init__` (`dev/gis_worker/remediation_local.py:39-41`) and line 16:
```python
# The only local branch the attested operators run on. Every operator that checks the branch reads this.
GIS_BRANCH='gis-unlock'
...
    def check_frozen(self):
        if fingerprint()['branch']!=GIS_BRANCH:raise t2.t1.SafetyError('WRONG_BRANCH')
```
`dev/gis_local/t0-rebuild/README.md:31`:
> อยู่บนบรานช์ชื่อ **`gis-unlock`** ตรงตัว ตัวรันเทียบชื่อบรานช์กับ `GIS_BRANCH` ใน `dev/gis_worker/remediation_local.py` ถ้าเป็น detached HEAD หรือบรานช์ชื่ออื่นจะหยุดด้วย `WRONG_BRANCH`

Because this repo is currently on branch `07_11-chayakorn-c25`, any operator subclassing `DashboardLocal` / `remediation_local.Local` will fail `check_frozen()` with `SafetyError('WRONG_BRANCH')` unless running on `gis-unlock` (or `GIS_BRANCH` / operator behavior is handled appropriately).

---

## 5. Existing Tests & T1/T2 Harness Files

### 5.1 Backend Tests Covering Outside-Area / Boundary Checks

1. **`green-area-backend/tests/test_ldd_policy_native.py`**:
   - `test_slightly_outside_is_a_warning_far_outside_is_rejected` (`lines 299-310`): tests `BOUNDARY_OUTSIDE_MINOR` and `OUTSIDE_PROVINCE`, using `inside_square(bkk, half=400)` specifically to keep dataset outside-area share small.
   - `test_small_part_beyond_tolerance_needs_review` (`lines 313-318`): tests per-parcel `BOUNDARY_OUTSIDE_REVIEW_REQUIRED`.
   - `test_dataset_outside_share_needs_both_share_and_absolute_area` (`lines 321-330`):
     ```python
     def test_dataset_outside_share_needs_both_share_and_absolute_area(tmp_path, bkk, monkeypatch):
         cases = edge_cases(bkk)
         raw = make_zip([parcel(cases['slightly'])])  # only parcel, partly outside: share high, area < 1 ha
         report, details = run(tmp_path, raw)
         assert report['valid'] and details['outcome'] == 'accepted_with_warnings'
         monkeypatch.setattr(policy, 'DATASET_OUTSIDE_MIN_M2', 0.0)
         again = tmp_path / 'again'; again.mkdir()
         report, details = run(again, raw)
         assert not report['valid'] and report['error_code'] == 'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'
         assert details['outcome'] == 'review_required'
     ```
   - `test_parcel_accepted_by_the_old_0002_degree_buffer_is_not_newly_rejected` (`lines 333-344`): tests OCHA vs GADM `0.002` degree buffer.
   - Producer vs GADM boundary tests (`lines 358+`).
   - Run via pinned Linux Docker image in `dev/gis_local/run_review_fix_tests.ps1:34-45`.
2. **`green-area-backend/tests/test_ldd_policy.py`**:
   - `test_boundary_tiers` (`lines 204-212`): unit-tests `policy.boundary_tier(...)`.
   - `test_outcome_categories` (`lines 240-248`): unit-tests `policy.outcome(...)`.
   - `test_policy_codes_fit_the_migration_034_report_pattern` (`lines 251-255`): checks `FATAL | REVIEW | MINOR` codes.
3. **`green-area-backend/tests/test_ldd_native.py`**:
   - `test_report_audit_matches_the_rules_in_migration_050` (`lines 325-351`, specifically line 337 `assert set(audit['boundary']) == {'minor', 'review', 'fatal', 'outside_area_m2'}`).
4. **`green-area-backend/tests/test_ldd_upload_api.py`**:
   - Mocked upload endpoint & `LocalLddStore` / `preflight_zip` tests (`lines 1-442`).

### 5.2 T1/T2 Test Harness Files & LDD Lifecycle Harnesses

- **`dev/gis_local/tests/t1_cases.py`** (lines 1-460):
  - Runs pure SQL invariant/ACL/queue/activation/concurrency checks against `postgres` and `gis_t1_upgrade`.
  - Note `private_functions_owner_and_search_path` (`line 179-181`): requires every function in schema `gis` to be owned by `gis_owner`, have pinned `search_path` (`proconfig IS NOT NULL`), and be `SECURITY DEFINER` (except five explicitly listed `IMMUTABLE` helpers). Any new SQL function in migration `055` must obey this or the T1 suite will fail.
  - Any new dataset-set / multi-upload tables or RPCs added in `055` would need RLS, immutability, ACL, and state-transition cases added here (or in `upload_055_lifecycle.sql`).
- **`dev/gis_local/t2_local.py`** (lines 1-133): T2 local runner (`resume`, `stop`, `proof`, `migrate`, `serve`).
- **`dev/gis_local/t2_checks.py`** (lines 1-53): runs mocked unit (`test_gis_api_unit.py`, `test_gis_runtime_unit.py`) and regression (`test_auth_dependencies.py`, `test_endpoints.py`, `test_gis_legacy_mount.py`) pytest suites with network restricted to loopback.
- **`dev/gis_local/t2_integration.py`** (lines 1-559): real Auth -> FastAPI TestClient -> SDK/PostgREST -> PostgreSQL E2E tests for catalog/editions/jobs/activation/officers/CORS (currently tests synthetic `ndvi-valid-v1` fixtures, not LDD uploads).
- **LDD-specific local integration harnesses**:
  - `dev/gis_local/ldd_prepare_checks.py` (tests `POST /gis/datasets/{id}/ldd-uploads`, validation job, prepare job, verify).
  - `dev/gis_local/ldd_publication_checks.py` (tests LDD upload -> validate -> prepare -> verify -> publication activate/rollback/withdraw).
  - `dev/gis_local/ldd_publication_v2_local.py` (W5 readiness proof up to ledger 52).

---

## 6. `docs/gis/ldd-field-policy.md` on Dataset Outside Share

- **Outcomes table** (`docs/gis/ldd-field-policy.md:11`):
  > `| Review Required | valid=false; every error is in the REVIEW set | unknown or unmapped codes, a small part outside the tolerance, outside share too high, declared area differs by more than 1 %, too many repairs |`
- **Boundary source** (`docs/gis/ldd-field-policy.md:80-85`):
  - Describes `province_boundaries_ldd.json` (`ldd-boundaries-v1`): 41 `ldd-package` outlines and 36 `ocha-cod-ab` outlines; notes that in real central-region checks (`line 81`), *"the area outside is at most 0.007 % of a province (Sing Buri), usually under 0.00002 %"*.
- **Dataset outside share rule** (`docs/gis/ldd-field-policy.md:93`):
  > - Across the whole dataset, if the area outside the raw boundary is more than 1 % of the total and more than 1 ha, the dataset needs review. The 1 ha floor stops one small edge parcel from turning a small dataset into Review Required.
- **Unchanged threshold provenance note** (`docs/gis/ldd-field-policy.md:103`):
  > These thresholds were set before any real file was available, and no sample was used to tune them.
- **Deferred review-approval note** (`docs/gis/ldd-field-policy.md:138`):
  > 4. Add a review workflow so that an officer can approve or reject a Review Required edition with a reason. Until then, Review Required means not usable.
