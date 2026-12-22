-- After the way back from 058: rights work as they did before 058. Expected rights come from t.officer_expected and
-- t.plain_expected, so the same checks cover "nobody changed" and "an admin changed two roles after 058".
DO $t$ DECLARE o uuid:=current_setting('t.officer')::uuid; u uuid:=current_setting('t.plain')::uuid; a uuid:=current_setting('t.admin')::uuid;
 p record; ok boolean; v jsonb;
BEGIN
 IF EXISTS(SELECT 1 FROM public.profiles WHERE role NOT IN ('user','admin')) THEN RAISE EXCEPTION 'T_BACK_ROLE_LEFT'; END IF;
 FOR p IN SELECT * FROM (VALUES (o,current_setting('t.officer_expected')::boolean),(u,current_setting('t.plain_expected')::boolean)) x(id,officer) LOOP
  v:=public.gis_read(p.id,'me','{}');
  IF (v->>'officer')::boolean<>p.officer OR (v->'capabilities' ? 'read_catalog')<>p.officer THEN RAISE EXCEPTION 'T_BACK_ME %',v; END IF;
  ok:=p.officer;
  BEGIN PERFORM public.gis_read(p.id,'datasets','{}'); EXCEPTION WHEN insufficient_privilege THEN ok:=NOT p.officer; END;
  IF NOT ok THEN RAISE EXCEPTION 'T_BACK_READ'; END IF;
 END LOOP;
 IF NOT public.gis_read(a,'me','{}')->'capabilities' ?& ARRAY['grant_officer','revoke_officer'] THEN RAISE EXCEPTION 'T_BACK_ADMIN_CAPS'; END IF;
 PERFORM public.gis_read(a,'officers','{}');
 PERFORM public.gis_command(a,gen_random_uuid(),'grant_officer',jsonb_build_object('user_id',u,'reason','t058'),false);
 IF NOT(public.gis_read(u,'me','{}')->>'officer')::boolean THEN RAISE EXCEPTION 'T_BACK_GRANT'; END IF;
 PERFORM public.gis_command(a,gen_random_uuid(),'revoke_officer',jsonb_build_object('user_id',u,'reason','t058'),false);
 IF (public.gis_read(u,'me','{}')->>'officer')::boolean THEN RAISE EXCEPTION 'T_BACK_REVOKE'; END IF;
 ok:=false; BEGIN UPDATE public.profiles SET role='gis_officer' WHERE id=u; EXCEPTION WHEN check_violation THEN ok:=true; END;
 IF NOT ok THEN RAISE EXCEPTION 'T_BACK_CHECK'; END IF;
END $t$;
