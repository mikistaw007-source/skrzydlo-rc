import pyarrow.fs as pf, pyarrow.parquet as pq, pyarrow as pa, sys, concurrent.futures as cf, pickle
W,S,E,N=18.56,54.325,18.72,54.42
s=pf.S3FileSystem(anonymous=True,region='us-west-2')
theme=sys.argv[1]; cols=sys.argv[2].split(','); out=sys.argv[3]
base='overturemaps-us-west-2/release/2026-11-18.0/theme='+theme
files=[f.path for f in s.get_file_info(pf.FileSelector(base)) if f.path.endswith('.parquet') or 'part' in f.path]
def stats(md,rg,name):
  sc=md.schema.to_arrow_schema()
  r=md.row_group(rg)
  for i in range(r.num_columns):
    c=r.column(i)
    if c.path_in_schema=='bbox.'+name: return c.statistics
def job(p):
  f=pq.ParquetFile(s.open_input_file(p)); md=f.metadata; hits=[]
  for rg in range(md.num_row_groups):
    a=stats(md,rg,'xmin');b=stats(md,rg,'xmax');c=stats(md,rg,'ymin');d=stats(md,rg,'ymax')
    if a is None or not a.has_min_max: hits.append(rg);continue
    if a.min<=E and b.max>=W and c.min<=N and d.max>=S: hits.append(rg)
  tabs=[]
  for rg in hits:
    t=f.read_row_group(rg,columns=cols+['bbox'])
    bb=t.column('bbox').combine_chunks()
    import pyarrow.compute as pc
    m=pc.and_(pc.and_(pc.less_equal(bb.field('xmin'),E),pc.greater_equal(bb.field('xmax'),W)),pc.and_(pc.less_equal(bb.field('ymin'),N),pc.greater_equal(bb.field('ymax'),S)))
    t=t.filter(m)
    if t.num_rows: tabs.append(t)
  return p,len(hits),tabs
res=[]
with cf.ThreadPoolExecutor(32) as ex:
  for p,h,t in ex.map(job,files):
    if h: print(p.split('/')[-1],h,sum(x.num_rows for x in t),flush=True)
    res+=t
T=pa.concat_tables(res) if res else None
print('rows',T.num_rows if T else 0)
pq.write_table(T,out)
