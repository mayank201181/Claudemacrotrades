-- Only the two server-side Edge Functions call these service-role RPCs.
CREATE SCHEMA IF NOT EXISTS a52_private;
REVOKE ALL ON SCHEMA a52_private FROM PUBLIC, anon, authenticated, service_role;
CREATE TABLE a52_private.generations (
  build text PRIMARY KEY CHECK (build ~ '^[0-9a-f]{20}$'),
  snapshot timestamptz NOT NULL,
  activated boolean NOT NULL DEFAULT false,
  created timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE a52_private.objects (
  hash bytea PRIMARY KEY,
  body bytea NOT NULL CHECK (octet_length(body) BETWEEN 1 AND 1500000)
);
CREATE TABLE a52_private.assets (
  build text REFERENCES a52_private.generations ON DELETE CASCADE,
  asset text CHECK (asset ~ '^[A-Z0-9_]{1,32}$'),
  hash bytea NOT NULL REFERENCES a52_private.objects,
  PRIMARY KEY (build,asset)
);
REVOKE ALL ON ALL TABLES IN SCHEMA a52_private FROM PUBLIC, anon, authenticated, service_role;
ALTER TABLE a52_private.generations ENABLE ROW LEVEL SECURITY;
ALTER TABLE a52_private.objects ENABLE ROW LEVEL SECURITY;
ALTER TABLE a52_private.assets ENABLE ROW LEVEL SECURITY;

CREATE FUNCTION public.a52_chart_stage(p_build text, p_snapshot timestamptz, p_asset text, p_body text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  payload bytea := decode(p_body,'base64');
  digest bytea := sha256(payload);
  ready boolean;
BEGIN
  -- Staging and activation serialize against one another. Concurrent asset uploads are allowed.
  PERFORM pg_advisory_xact_lock_shared(520512);
  INSERT INTO a52_private.generations(build,snapshot) VALUES (p_build,p_snapshot) ON CONFLICT DO NOTHING;
  SELECT activated INTO ready FROM a52_private.generations WHERE build=p_build AND snapshot=p_snapshot;
  IF NOT FOUND THEN RAISE EXCEPTION 'generation clock mismatch'; END IF;
  IF ready THEN
    IF EXISTS (SELECT 1 FROM a52_private.assets WHERE build=p_build AND asset=p_asset AND hash=digest) THEN
      RETURN;
    END IF;
    RAISE EXCEPTION 'activated generation is immutable';
  END IF;
  INSERT INTO a52_private.objects(hash,body) VALUES (digest,payload) ON CONFLICT DO NOTHING;
  INSERT INTO a52_private.assets(build,asset,hash) VALUES(p_build,p_asset,digest) ON CONFLICT DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM a52_private.assets WHERE build=p_build AND asset=p_asset AND hash=digest) THEN
    RAISE EXCEPTION 'immutable asset already exists';
  END IF;
END $$;

CREATE FUNCTION public.a52_chart_activate(p_build text, p_assets text[])
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  want text[];
  found_assets text[];
  cutoff timestamptz;
BEGIN
  PERFORM pg_advisory_xact_lock(520512);
  SELECT snapshot INTO STRICT cutoff FROM a52_private.generations WHERE build=p_build;
  IF EXISTS (SELECT 1 FROM a52_private.generations WHERE activated AND snapshot > cutoff) THEN
    RAISE EXCEPTION 'cannot replace a later release';
  END IF;
  SELECT array_agg(DISTINCT s ORDER BY s) INTO want FROM unnest(p_assets) s;
  SELECT array_agg(asset ORDER BY asset) INTO found_assets FROM a52_private.assets WHERE build=p_build;
  IF cardinality(p_assets) IS DISTINCT FROM 129 OR cardinality(want) IS DISTINCT FROM 129 OR want IS DISTINCT FROM found_assets THEN
    RAISE EXCEPTION 'incomplete private chart release';
  END IF;
  UPDATE a52_private.generations SET activated=true WHERE build=p_build;
  -- Keep the immediately preceding complete release for clients updating both tabs.
  DELETE FROM a52_private.generations WHERE (activated OR created < now() - interval '1 day')
    AND build NOT IN (SELECT build FROM a52_private.generations WHERE activated ORDER BY snapshot DESC,build DESC LIMIT 2);
  DELETE FROM a52_private.objects o WHERE NOT EXISTS (SELECT 1 FROM a52_private.assets a WHERE a.hash=o.hash);
END $$;

CREATE FUNCTION public.a52_chart_read(p_asset text, p_build text DEFAULT NULL)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT jsonb_build_object('build',g.build,'snapshot',g.snapshot,'body',encode(o.body,'base64'))
  FROM a52_private.generations g JOIN a52_private.assets a USING (build)
  JOIN a52_private.objects o USING (hash)
  WHERE g.activated AND a.asset=p_asset AND (p_build IS NULL OR g.build=p_build)
  ORDER BY g.snapshot DESC,g.build DESC LIMIT 1;
$$;
REVOKE ALL ON FUNCTION public.a52_chart_read(text,text), public.a52_chart_stage(text,timestamptz,text,text),
  public.a52_chart_activate(text,text[]) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.a52_chart_read(text,text), public.a52_chart_stage(text,timestamptz,text,text),
  public.a52_chart_activate(text,text[]) TO service_role;
