"""Standalone policy fixtures; no rendering, model loading or network requests."""
from host_budget_policy import eligible_render,native_host_cap,reserve_ok,GIB_BYTES
video=[
["448x256","512x224","256x448","384x288","288x384","320x320"],
["832x480","928x416","480x832","704x544","544x704","608x608"],
["832x480","960x416","480x832","736x544","544x736","640x640"],
["928x544","1088x448","544x928","832x608","608x832","704x704"],
["1024x576","1120x480","576x1024","864x640","640x864","768x768"],
["1120x640","1280x544","640x1120","960x736","736x960","832x832"],
["1312x736","1504x640","736x1312","1152x864","864x1152","992x992"],
["1632x928","1856x800","928x1632","1408x1056","1056x1408","1216x1216"],
["1888x1056","2144x928","1056x1888","1632x1216","1216x1632","1408x1408"]]
image=[
["736x1312","1088x1920","1536x2720","1856x3296","2144x3808","2592x4608","3072x5440"],
["864x1152","1248x1664","1728x2304","2112x2816","2432x3264","3008x4000","3456x4608"],
["1152x864","1664x1248","2304x1728","2816x2112","3264x2432","4000x3008","4608x3456"],
["1312x736","1920x1088","2560x1440","3296x1856","3840x2176","4608x2592","5120x2880"],
["1536x672","2176x928","3040x1312","3744x1600","4320x1856","5280x2272","6112x2624"],
["1024x1024","1408x1408","2048x2048","2464x2464","2816x2816","3456x3456","4096x4096"]]
frames=[1,5,17,22,23,48,56,73,90,107,124,125,141,158,175,192,209,240,260,515,1025]
def yes(s,n):return eligible_render("render",s,n,engine_qualified=True,reserved_pool_verified=True)
count=0
for row in video:
 for size in row:
  for f in frames:assert yes(size,f);count+=1
for row in image:
 for size in row:assert yes(size,1);count+=1
for size in ("256x256","256x2560","2560x256","2560x2560","256x6144","6144x256","6144x6144","512x224"):
 for f in (1,5,22,56,124,125):assert yes(size,f);count+=1
for size,f in (("0x32",56),("32x0",1),("33x64",56),("832x480",0),("832x480",-1),("abc",56),("832*480",56),("",1)):assert not yes(size,f);count+=1
for size,f in (("832x480",124),("480x832",56),("1024x1024",1)):
 assert yes(size,f) and (f==1 or (f-5)%17==0);count+=1
assert count==1235
assert not eligible_render("render","832x480",124,engine_qualified=False,reserved_pool_verified=True)
assert not eligible_render("render","832x480",124,engine_qualified=True,reserved_pool_verified=False)
assert not eligible_render("doctor","832x480",124,engine_qualified=True,reserved_pool_verified=True)
m={"MemTotal":61551276,"HugePages_Total":23040,"Hugepagesize":2048,"MemAvailable":5800000,"Hugetlb":47185920}
assert native_host_cap(m)==min(2917,min(m["MemTotal"]-m["Hugetlb"],m["MemAvailable"]-2500*1024-512*1024)//1024)
try:native_host_cap(dict(m,MemAvailable=3000*1024));raise AssertionError("RAM should fail closed")
except RuntimeError:pass
try:native_host_cap(dict(m,Hugetlb=1));raise AssertionError("Topology should fail closed")
except RuntimeError:pass
assert reserve_ok(8*GIB_BYTES,8*GIB_BYTES)
assert not reserve_ok(8*GIB_BYTES,6*GIB_BYTES)
assert reserve_ok(8*GIB_BYTES,6*GIB_BYTES,output_floor_gib=6)
assert not reserve_ok(8*GIB_BYTES-1,6*GIB_BYTES,output_floor_gib=6)
assert not reserve_ok(8*GIB_BYTES,6*GIB_BYTES-1,output_floor_gib=6)
print("1235 geometry/frame predicates + 11 independent safety policy checks passed")
