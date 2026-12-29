"""Nanami | projected portrait. Blender 5.3 background."""
import bpy as B, sys
from pathlib import Path
from math import *
root=Path(__file__).parent
B.ops.wm.read_factory_settings(use_empty=True)
sc=B.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=14
sc.cycles.use_denoising=False
sc.cycles.max_bounces=1
sc.render.film_transparent=True
sc.render.resolution_x=sc.render.resolution_y=244
sc.render.resolution_percentage=100
sc.view_settings.view_transform='Standard'
sc.world=B.data.worlds.new('Dusk')
sc.world.color=(.13,.11,.10)
def obj(name,data):
 o=B.data.objects.new(name,data);sc.collection.objects.link(o);return o
def mesh(name,v,f,mat,uv):
 me=B.data.meshes.new(name);me.from_pydata(v,[],f);me.update();o=obj(name,me);me.materials.append(mat)
 for p in me.polygons:p.use_smooth=True
 layer=me.uv_layers.new()
 for i,a in enumerate(me.loops):layer.data[i].uv=uv[a.vertex_index]
 return o
m=B.data.materials.new('Evening • calibrated projection');m.use_nodes=True
n=m.node_tree.nodes;link=m.node_tree.links.new
p=n.get('Principled BSDF')
p.inputs['Base Color'].default_value=(.015,.012,.011,1)
p.inputs['Roughness'].default_value=.85
p.inputs['Specular IOR Level'].default_value=0
tex=n.new('ShaderNodeTexImage')
tex.image=B.data.images.load(str(root/'reference.png'))
link(tex.outputs[0],p.inputs['Emission Color']);p.inputs['Emission Strength'].default_value=1.015
def g(x,y,w,h):return exp(-(x/w)**2-(y/h)**2)
def smooth(x):
 t=min(1,max(0,x));return t*t*(3-2*t)
def depth(x,y,L,R):
 # Measured cross sections, tapered bust. Front towards camera.
 r=(x-(L+R)/2)/((R-L)/2)
 a=(x-274)*.99+(y-99)*.13
 b=(y-99)*.99-(x-274)*.13
 head=75*sqrt(max(0,1-.96*r*r))*sqrt(max(.06,1-((y-111)/123)**2))
 jaw=smooth((116-b-.010*a*a)/19)*smooth((77-abs(a))/12)
 nose=15*g(a,b-34,11,12)+10*g(a,b-17,9,24)
 cheeks=6*g(abs(a)-37,b-25,22,23)
 eye=-7*g(abs(a)-34,b,22,10)+4*g(abs(a)-34,b+14,21,7)
 lips=7*g(a,b-67,23,10)
 chin=14*g(a,b-97,27,14)
 hair=13+53*sqrt(max(0,1-r*r))*smooth((124-y)/94)
 neck=37*sqrt(max(0,1-((x-258)/50)**2))
 top=hair*(1-jaw)+jaw*(head+eye+cheeks+nose+lips+chin)
 top=max(top,neck*smooth((y-147)/42))
 torso=62*sqrt(max(0,1-.96*r*r))+15*g(abs(x-253)-72,y-393,45,64)
 torso+=3*sin((x+y*.11)*.153)*smooth((y-248)/46)
 return top+(torso-top)*smooth((y-224)/90)
rings=[(3,252,298),(6,239,310),(13,224,327),(25,206,341),(41,196,349),(62,189,355),(85,184,360),(107,177,364),(142,171,368),(186,168,371),(218,169,374),(244,172,379),(253,172,380),(254,162,387),(256,132,396),(260,117,405),(268,105,418),(276,80,431),(295,70,443),(314,62,457),(342,56,471),(375,51,481),(406,49,491),(438,48,498)]
def section(y):
 for (y0,l,r),(y1,ll,rr) in zip(rings,rings[1:]):
  if y<=y1:break
 t=(y-y0)/(y1-y0);left=l+(ll-l)*t;right=r+(rr-r)*t
 if y>268:
  left=max(left,85-16*smooth((y-268)/77))
  right=min(right,410+45*smooth((y-265)/90))
 if y>=354:
  dx=47-sqrt(max(0,47**2-(y-354)**2))
  left+=dx;right-=dx
 return left,right
v=[];uv=[];f=[];controls=[]
N=144
# Continuous front and rounded reverse, shared silhouette
for j in range(399):
 y=j+3;L,R=section(y)
 for i in range(2*N):
  a=pi*(i/N-.5);x=(L+R)/2+sin(a)*(R-L)/2
  d=depth(x,y,L,R)
  if i>N:d=d*(1-smooth(-cos(a)*9))-60*(-cos(a))**.6
  v.append(((x-258)/70,-d/70,(200-y)/70))
  uv.append(((x if i<=N else L+1)/610,1-y/572))
  if i<=N:controls.append((len(v)-1,x,y,d))
  if j:
   k=len(v)-1;b=j*2*N+(i+1)%(2*N);f.append((k,b,b-2*N,k-2*N))
lashes=[]
startface=len(f)
for side,(cx,cy,slope) in zip((-1,1),[(242,94,.103),(312,104,.092)]):
 for j in range(49):
  u=j/24-1
  x=cx+side*(u*18.4+1.2)
  y=cy+(x-cx)*slope+4.2-4.5*u*u-1.45*u
  point=min((q for q in controls if abs(q[1]-x)<3 and abs(q[2]-y)<3),key=lambda q:(q[1]-x)**2+(q[2]-y)**2)
  w=(1-u*u)**.57*(1.86+.58*u)
  for sign in (-1,1):
   v.append(((x-258)/70,-(point[3]+4)/70,(200-y)/70))
   uv.append((0,0))
   lashes.append((len(v)-1,sign*w))
  a=len(v)-1
  if j:f.append((a-3,a-2,a,a-1))
o=mesh('Nanami • continuous portrait',v,f,m,uv)
lash=B.data.materials.new('Sable lashes');lash.use_nodes=True
lp=lash.node_tree.nodes.get('Principled BSDF')
lp.inputs['Base Color'].default_value=(.018,.006,.006,1)
lp.inputs['Emission Color'].default_value=(.042,.012,.012,1)
lp.inputs['Emission Strength'].default_value=.82
o.data.materials.append(lash)
for j in range(startface,len(f)):o.data.polygons[j].material_index=1
o.shape_key_add(name='Basis')
def key(name):return o.shape_key_add(name=name,from_mix=False)
turn=key('Turn');nod=key('Nod');tilt=key('Tilt');jaw=key('Open');blink=key('Blink');rest=key('Rest');breath=key('Breath')
for h in (turn,nod,tilt,breath):h.slider_min=-1
for i,(X,Y,Z) in enumerate(v):
 x=X*70+258;y=200-Z*70;d=-Y*70
 w=smooth((288-y)/103)
 turn.data[i].co=(X+.092*(d-17)*w/70,Y+.092*(x-265)*w/70,Z)
 nod.data[i].co=(X,Y-.078*(171-y)*w/70,Z-.078*(d-15)*w/70)
 tilt.data[i].co=(X-.074*(191-y)*w/70,Y,Z+.074*(x-262)*w/70)
 breath.data[i].co.z+=.029*g(x-260,y-268,240,65)
for i,x,y,d in controls:
 a=x-269;b=y-166.2-.119*a
 gap=exp(-(a/16.8)**4)
 jaw.data[i].co.z-=(3.35*tanh(b/1.42)*gap*exp(-(b/12)**2)+2.1*g(a,b-24,30,18))/70
 jaw.data[i].co.y+=.034*g(a,b-23,30,17)
 rest.data[i].co.z+=.82*b*g(a,b,17,5)/70
 for cx,cy,s in [(242,94,.103),(312,104,.092)]:
  ax=x-cx;by=y-cy-s*ax
  if abs(ax)<27 and abs(by)<21:
   u=ax/19
   target=4.2-4.2*u*u
   cover=smooth((21-abs(ax))/5)
   z=by-target
   blink.data[i].co.z+=.99*z*cover*smooth((21-abs(z))/10)/70
for index,w in lashes:
 blink.data[index].co.z+=(w-.1)/70
cam=B.data.cameras.new('Portrait');cam.type='ORTHO';cam.ortho_scale=419/70
sc.camera=obj('Camera',cam);sc.camera.location=(.06,-18,-.06);sc.camera.rotation_euler=(pi/2,0,0)
def pose(t,lev,mode,shut=False):
 turn.value=.75*t;tilt.value={'listen':-.86,'talk':.12,'report':.51}[mode]+.25*t
 nod.value=t*(.94 if mode=='report' else .38);breath.value=.9*t
 blink.value=float(shut);jaw.value=max(0,lev-1);rest.value=int(lev==0)
def render(name):
 sc.render.filepath=str(root/'frames'/(name+'.png'));B.ops.render.render(write_still=True)

B.ops.file.pack_all()
sc.frame_start=1;sc.frame_end=72;sc.render.fps=12
for frame in range(1,73):
 pose(sin(frame*pi/18),1+sin(frame*1.5)*.68,'listen' if frame<19 else 'talk' if frame<49 else 'report',frame in (17,18,57))
 for h in (turn,tilt,nod,breath,jaw,blink,rest):h.keyframe_insert(data_path='value',frame=frame)
sc.frame_set(26)
B.ops.wm.save_as_mainfile(filepath=str(root/'Nanami.blend'),compress=True)
o.data.shape_keys.animation_data_clear()
for md in ['listen','talk','report']:
 for k in range(5):
  for level in ([0] if md=='listen' else [0,1,2]):
   pose((k-2)/2,level,md)
   if '--lids-only' not in sys.argv:render(f'{md}{k}{level}')
   for phase,amount in [('h',.54),('b',1)]:
    pose((k-2)/2,level,md,amount)
    render(f'{md}{k}{phase}{level or ""}')
