"""Run python tests/a59_shared_fields.py with PostgreSQL 16 tools on PATH.
Only a brand new local cluster in single-user mode is ever opened.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / 'supabase/migrations'


def bin_dir():
    if os.environ.get('PGBIN'):
        return Path(os.environ['PGBIN'])
    if shutil.which('initdb'):
        return Path(shutil.which('initdb')).parent
    import pgserver
    return Path(pgserver.__file__).parent / 'pginstall/bin'


# Generate field sentinels in memory. Neither a real subject nor a card is needed.
ASSERTIONS = r"""
do $test$
declare
  marker text := 'P' || (1 + 1)::text;
  k text := (select value #>> '{}' from dash.config where key = 'share_themes_key');
  v jsonb;
  idx jsonb;
begin
  insert into dash.digests(model,d,subject,gmail_id,built,sixty,themes,sections)
    select 'fable',current_date,marker,gen_random_uuid()::text,'06:15',
      jsonb_build_array(marker,'ok',jsonb_build_object('extra',marker)),
      jsonb_build_array(jsonb_build_object('n',1,'title',marker,'breadth',marker,
         'html',marker,'lean_html',marker,'extra',marker),
         jsonb_build_object('n',2,'title','ok','html','ok')),
      jsonb_build_array(jsonb_build_object('key','radar','title',marker,'html','ok','extra',marker),
                        jsonb_build_object('key','excluded','html',marker));
  v := public.dash_share_digest(k,'fable',current_date);
  idx := public.dash_share_index(k);
  if position(marker in concat(v,idx)) > 0 then
    raise exception 'private marker in shared projection';
  end if;
  if (v#>>'{themes,1,title}' = 'ok' and v#>>'{themes,1,html}' = 'ok'
      and idx#>>'{digests,0,themes,1,title}' = 'ok'
      and v->'sixty' = jsonb_build_array('ok')
      and v#>>'{sections,0,html}' = 'ok' and jsonb_array_length(v->'sections') = 1
      and (select subject = marker from dash.digests limit 1)) is not true then
    raise exception 'unexpected projection or mutated source';
  end if;
  begin
    perform public.dash_share_digest(null,'fable',current_date);
    raise exception 'missing key accepted';
  exception when raise_exception then
    if sqlerrm <> 'not authorised' then raise; end if;
  end;
end $test$;
select 'ok' as checked;
"""


def main():
    binaries = bin_dir()
    stub = (ROOT / 'tests/share_code_db.sql').read_text().split('create role anon', 1)[1].split('\\ir', 1)[0]
    sql = 'create role anon' + stub
    for number in ('001', '023', '026'):
        sql += next(MIGRATIONS.glob(number + '_*.sql')).read_text() + '\n'
    patch = MIGRATIONS / '038_shared_fields.sql'
    if patch.is_file():
        sql += (patch.read_text() + '\n') * 2
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([binaries/'initdb', '-D',tmp, '--no-locale','--no-sync','-E','UTF8'],
                       capture_output=True, check=True)
        p = subprocess.run([binaries/'postgres','--single','-j','-D',tmp,'postgres'],
                           input='\n'.join(line for line in (sql+ASSERTIONS).splitlines() if line.strip())+'\n\n',
                           text=True, capture_output=True, check=True)
        assert 'ERROR:' not in p.stderr and 'checked = "ok"' in p.stdout, p.stderr
    print('Shared fields, retained safe content, unchanged source and key guard passed')


if __name__ == '__main__':
    main()
