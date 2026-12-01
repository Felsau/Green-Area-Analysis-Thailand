-- 054 LDD validation reports may name the boundary asset whose 36 non-package outlines come from OCHA.
-- province_boundaries_ldd.json keeps the province layer shipped in the LDD package for the same 41 provinces as
-- 053 (byte for byte) and replaces the GADM outline of the other 36 with the OCHA cod-ab-tha ADM1 outline
-- (HDX tha_admin_boundaries.shp.zip, CC BY-IGO), simplified 25 m in UTM with preserve_topology (source
-- ocha-cod-ab, adm1_pcode kept). 053 is left as applied (its sha256 is bound by the ledger and the approval
-- records), so its header still describes the 41-province asset with GADM; this header is the current one.
-- A report naming the new asset is checked exactly as a report naming the 053 asset: the previous function is
-- called with that hash, so every rule of 034/049/050/051/053 applies unchanged, and the stored report keeps
-- the hash it carried. The 053, 24-province and GADM hashes are still accepted; any other is refused.
-- Nothing here changes what passes validation, prepare or publication.
-- The attested operator supplies BEGIN/runtime proof and the INSERT-only ledger entry.
DO $guard$ BEGIN
 IF current_database() NOT IN ('postgres','gis_t1_upgrade') OR NOT gis.target_ok()
 OR NOT EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version=53 AND sha256='7db4320ec7b651a0c823d483469771e9af176829b5c5fbb87a713f707a0fe9a3')
 OR EXISTS(SELECT 1 FROM gis.schema_migrations WHERE version>=54)
 OR NOT EXISTS(SELECT 1 FROM gis.environment WHERE singleton AND NOT activation_enabled
 AND runtime_instance=current_setting('gis.runtime_instance',true) AND baseline_fingerprint=current_setting('gis.baseline_fingerprint',true))
 THEN RAISE EXCEPTION 'GIS_LOCAL_BASELINE_053_REQUIRED';END IF;
END $guard$;
SET LOCAL ROLE gis_owner;
SELECT gis.assert_environment();

ALTER FUNCTION gis.validate_ldd_report(jsonb,gis.editions,gis.jobs) RENAME TO u054_previous_validate_ldd_report;
CREATE FUNCTION gis.validate_ldd_report(p_report jsonb,p_edition gis.editions,p_job gis.jobs) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gis AS $f$
BEGIN
 IF jsonb_typeof(p_report)='object' AND p_report->>'boundary_sha256'='f08e0a55b5e689a781b0917abd13d3613df1cb5a30a759a3fad6ae3bedc047ea' THEN
  PERFORM gis.u054_previous_validate_ldd_report(
   jsonb_set(p_report,'{boundary_sha256}',to_jsonb('49473e7e59aeecfe4b3dff1c9b6ebc21ffe859fa76de47c46c45e1d55dae93a3'::text)),p_edition,p_job);
 ELSE
  PERFORM gis.u054_previous_validate_ldd_report(p_report,p_edition,p_job);
 END IF;
END $f$;

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='gis' AND p.proname IN ('validate_ldd_report','u054_previous_validate_ldd_report') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,anon,authenticated,service_role,gis_worker,gis_native_worker,gis_gee_mock_worker,gis_gee_live_worker,gis_gee_safety_worker,gis_gee_transport_recorder,gis_gee_https_worker,gis_gee_https_recorder',f.sig);
 END LOOP;
END $acl$;
RESET ROLE;
NOTIFY pgrst,'reload schema';
