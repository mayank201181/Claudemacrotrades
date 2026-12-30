"""Enumerate definitions from tracked source, never execute project code or SQL."""
import ast, json, re, shlex, textwrap
from pathlib import PurePosixPath
import tinycss2
from tree_sitter import Language, Parser
import tree_sitter_javascript as js, tree_sitter_typescript as ts, tree_sitter_cpp as cpp, tree_sitter_bash as sh

parsers = {k: Parser(Language(v())) for k, v in (
    ('js', js.language), ('ts', ts.language_typescript), ('cpp', cpp.language), ('sh', sh.language))}
languages = dict.fromkeys(('js','mjs','cjs','gs'),'js') | dict.fromkeys(('ts','mts','cts'),'ts') | {
    'cpp':'cpp','hpp':'cpp','sh':'sh'}
functions = set('function_declaration function_expression generator_function_declaration generator_function '
                'arrow_function method_definition function_definition lambda_expression function_signature '
                'method_signature abstract_method_signature'.split())

def trees(text, language):
    data = text.encode()
    tree = parsers[language].parse(data)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.named_children))
        if node.type not in functions:
            continue
        key = node.child_by_field_name('name')
        if language == 'cpp':
            key = node.child_by_field_name('declarator')
            while key and key.child_by_field_name('declarator'):
                key = key.child_by_field_name('declarator')
        parent = node.parent
        if key is None and parent and parent.type in ('variable_declarator','pair','assignment_expression','public_field_definition'):
            key = (parent.child_by_field_name('name') or parent.child_by_field_name('key') or
                   parent.child_by_field_name('left'))
        name = key.text.decode() if key else ''
        if not re.fullmatch(r'[\w$.#:-]{1,96}',name):
            name = '<'+node.type+'>'
        yield 'function', name, *node.start_point, node.end_byte-node.start_byte, language

def styles(text):
    def walk(rules):
        for r in rules:
            if r.type not in ('qualified-rule','at-rule'):
                continue
            selector = tinycss2.serialize(r.prelude).strip()
            if r.type=='at-rule':
                selector = '@'+r.lower_at_keyword+' '+selector
            clean = re.sub(r'\s+',' ',selector)
            yield 'CSS', clean[:108], r.source_line-1, r.source_column-1, len(r.serialize().encode()), 'css'
            if r.type=='at-rule' and r.content and r.lower_at_keyword not in ('font-face','page','property','counter-style'):
                yield from walk(tinycss2.parse_rule_list(r.content))
    yield from walk(tinycss2.parse_stylesheet(text))

def sql(text,embedded=False):
    # A row per migration version. Grant / drop / comment statements aren't definitions.
    starts = list(re.finditer(r'(?im)\bcreate\s+(?:or\s+replace\s+)?(?:function|procedure)\s+([\w."]+)\s*\(', text))
    if embedded:
        # Exclude the sed patterns that *find* definitions, keep injected fixtures.
        starts=[r for r in starts if text[r.start()-1:r.start()]!='^']
    for i,r in enumerate(starts):
        name = r[1].replace('"','')
        body = text[r.start():starts[i+1].start() if i+1<len(starts) else None]
        end = re.search(r'(?is)\bas\s+(\$\w*\$).*?\1[^;]*;',body)
        size = len(body[:end.end() if end else body.find(';')+1 or None].encode())
        if embedded and not end and '"' in body.splitlines()[0]:
            size=len(body.split('"',1)[0].encode())
        yield ('RPC' if name.startswith('public.dash_') else 'function', name,
               text.count('\n',0,r.start()),r.start()-text.rfind('\n',0,r.start())-1,size,'sql')

# Non-stdlib, non-local imports found on the pinned tree, including optional validators.
pip = {s:s for s in '''QuantLib cryptography financepy holidays lxml mpmath numba numpy openpyxl pandas
pgserver playwright pyarrow pypdf pytest requests scipy websockets xlrd'''.split()}
pip.update(dateutil='python-dateutil',exchange_calendars='exchange-calendars',
           pandas_ta_classic='pandas-ta-classic',talib='TA-Lib',yaml='PyYAML')
def imports(node):
    if isinstance(node,ast.Import):
        return [(a.name.split('.')[0],a) for a in node.names]
    if isinstance(node,ast.ImportFrom) and node.module and not node.level:
        return [(node.module.split('.')[0],node)]
    return []

def deps(path, text):
    name = PurePosixPath(path).name
    if name in ('package.json','package-lock.json','.package-lock.json'):
        doc = json.loads(text)
        lines = {}
        for i,code in enumerate(text.splitlines()):
            match = re.match(r'\s*"([^"]+)"\s*:',code)
            if match:
                lines.setdefault(match[1],(i,code.index('"'),len(code.strip().encode())))
        for key in ('dependencies','devDependencies','optionalDependencies','peerDependencies','packages'):
            for pkg in doc.get(key,{}):
                if pkg:
                    token = pkg.split('node_modules/')[-1]
                    yield 'dependency', token, *lines[pkg], 'npm '+key
    if 'requirements' in name and name.endswith('.txt'):
        for i,line in enumerate(text.splitlines()):
            m = re.match(r'\s*([a-z0-9][a-z0-9_.-]*)',line,re.I)
            if m:
                yield 'dependency',m[1],i,m.start(1),len(line.strip().encode()),'pip'
    if path.startswith('.github/') or name.endswith('.sh'):
        for row in re.finditer(r'(?m)\b(pip3?|npm) (?:install|i)\s+((?:[^\n]*\\\n)*[^\n]*)',text):
            skip = False
            for word in shlex.split(row[2].replace('\\\n',' '),comments=True):
                if skip:
                    skip=False
                    continue
                if word in ('-r','--requirement','--target','--prefix','--index-url'):
                    skip=True
                    continue
                if word.startswith(('#',';','&','|')):
                    break
                if not word.startswith("-") and re.fullmatch(r'[a-zA-Z0-9_.-]+(?:[=><!~][^ ]*)?',word):
                    n = text.index(word,row.start(2))
                    yield 'dependency',re.split('[=<>!~]',word)[0],text.count('\n',0,n),n-text.rfind('\n',0,n)-1,len(word),row[1]
    if not path.startswith('node_modules/') and name.endswith(('.ts','.js','.mjs','.cjs','.html')):
        specs = [(r"""(?:\brequire\s*\(|\bimport\s*\(|\bfrom\s+)\s*['"](jsdom|playwright|jose|@vercel/blob)['"]""",'npm import'),
                 (r"""cdn\.jsdelivr\.net/npm/(@supabase/supabase-js)@""",'npm CDN'),
                 (r"""vendor/(lightweight-charts)-[\d.]+/""",'npm bundled')]
        for pat,role in specs:
            for m in re.finditer(pat,text):
                yield 'dependency',m[1],text.count('\n',0,m.start(1)),m.start(1)-text.rfind('\n',0,m.start(1))-1,len(m[1]),role
    if name.endswith(('.ts','.mts')):
        for m in re.finditer(r'\bnpx\s+(?:-y\s+)?(tsx)\b',text):
            n=m.start(1)
            yield 'dependency',m[1],text.count('\n',0,n),n-text.rfind('\n',0,n)-1,3,'npm CLI'
    if path.startswith('supabase/') and name.endswith('.ts'):
        for m in re.finditer(r"""['"]npm:((?:@[^/]+/)?[\w.-]+)(?:@[^'"]+)?['"]""",text):
            yield 'dependency',m[1],text.count('\n',0,m.start()),m.start()-text.rfind('\n',0,m.start())-1,len(m[0]),'npm import'

def symbols(path, text):
    ext = path.rsplit('.',1)[-1]
    yield from deps(path,text)
    if path.startswith('.github/workflows/'):
        yield 'workflow',path.rsplit('/',1)[-1],0,0,len(text.encode()),'Actions'
    if ext=='py':
        lengths = [0]
        for line in text.splitlines(keepends=True):
            lengths.append(lengths[-1]+len(line.encode()))
        for node in ast.walk(ast.parse(text.lstrip('\ufeff'))):
            for name,where in imports(node):
                if name in pip:
                    yield 'dependency',pip[name],where.lineno-1,where.col_offset,len(name),'pip import'
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):
                size = lengths[node.end_lineno-1]+node.end_col_offset-lengths[node.lineno-1]-node.col_offset
                yield 'function',getattr(node,'name','<lambda>'),node.lineno-1,node.col_offset,size,'python'
    if ext in ('yml','sh','txt'):
        # Parse embedded Python as source text only. Preserve the indentation
        # relative to the containing file when reporting spans and dates.
        pat = r"""(?m)^([ \t]*)python3?\s+[^\n]*?<<['"]?(\w+)['"]? *\n([\s\S]*?)^\1\2 *$"""
        for m in re.finditer(pat, text):
            offset = text.count('\n',0,m.start(3))
            block = textwrap.dedent(m[3])
            for k,n,row,col,size,lang in symbols('snippet.py',block):
                lead = len(m[1])
                newlines = block.encode()[len(''.join(block.splitlines(True)[:row]).encode())+col:][:size].count(b'\n')
                yield k,n,offset+row,col+lead,size+lead*newlines,'embedded '+lang
    if ext in languages:
        yield from trees(text,languages[ext])
    if ext=='sql':
        yield from sql(text)
    if ext in ('sh','ts') and not path.startswith('node_modules/') and 'test' in path:
        yield from sql(text,embedded=True)
    if ext in ('css','append'):
        yield from styles(text)
    if ext in ('html','js','mjs','cjs','gs','svg','ts','py'):
        for m in re.finditer(r'(?is)<(style|script)\b[^>]{0,300}>(.*?)</\1\s*>',text):
            if m[1].lower()=='script' and ext!='html':
                continue
            start = m.start(2)
            gen = styles(m[2]) if m[1].lower()=='style' else trees(m[2],'js')
            for k,n,row,col,size,lang in gen:
                extra = 0 if row else start - text.rfind('\n',0,start)-1
                yield k,n,row+text.count('\n',0,start),col+extra,size,'inline '+lang
    if ext=='js' and path.startswith('site/'):
        # Four stylesheets injected by trend, countries and drivers.
        pattern = r"""(?s)const\s+(\w+)\s*=\s*document\.createElement\(['"]style['"]\);.{0,200}?\1\.textContent\s*=\s*`([^`]+)`"""
        for m in re.finditer(pattern,text):
            start=m.start(2)
            for k,n,row,col,size,lang in styles(m[2]):
                extra = 0 if row else start - text.rfind('\n',0,start)-1
                yield k,n,row+text.count('\n',0,start),col+extra,size,'injected '+lang
    if ext=='yml':
        for m in re.finditer(r'(?m)^( +)(?:- )?run: [|>][-+]?\s*\n((?:(?:\1 +[^\n]*| *)\n)+)',text):
            for k,n,r,c,s,lang in trees(m[2],'sh'):
                yield k,n,r+text.count('\n',0,m.start(2)),c,s,'shell step'
