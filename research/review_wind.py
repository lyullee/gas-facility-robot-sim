"""No-penetration potential-flow approximation, explicitly excluding turbulence."""
import ctypes as ct
import json
from pathlib import Path
import subprocess
import time
import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.linalg import cg, LinearOperator
from review_mobility import ROOT,OUT,LOW,STEP,prepare


def build_bridge():
    lib=OUT/"libreview_gaden-v2.so"
    if lib.exists():return lib
    text=Path("/opt/bridge/gaden_bridge.cpp").read_text()
    text=text.replace("const unsigned char* occupancy = nullptr)","const unsigned char* occupancy = nullptr, const float* field = nullptr)")
    text=text.replace("std::vector<Vector3> wind(env.numCells(), {wind_x, wind_y, 0});",
        "std::vector<Vector3> wind(env.numCells(), {wind_x, wind_y, 0});\n        if(field) for(size_t i=0;i<env.numCells();++i) wind[i]={field[3*i],field[3*i+1],field[3*i+2]};")
    text+='''\nextern "C" void* make_review_gas(float x,float y,float z,float rate,const unsigned char* occ,const float* bounds,const float* field){
      return make_gaden_impl(x,y,z,rate,0,0,nullptr,0,nullptr,0,bounds,occ,field);}
extern "C" void sample_review_batch(void* h,const float* xyz,int n,float* result){
      auto& sim=*static_cast<gaden::RunningSimulation*>(h);
      for(int i=0;i<n;i++) result[i]=sim.SampleConcentration({xyz[3*i],xyz[3*i+1],xyz[3*i+2]});}
extern "C" int review_filament_count(void* h){return static_cast<gaden::RunningSimulation*>(h)->GetFilaments().size();}
'''
    src=OUT/"review_gaden_bridge.cpp";src.write_text(text)
    subprocess.run(["g++","-std=c++20","-O2","-fPIC","-shared","-fopenmp",str(src),
        "-I/opt/gaden/include","-I/opt/gaden/third_party/DDA/include","-I/opt/gaden/third_party/DDA/third_party/glm",
        "-I/opt/gaden/third_party/yaml-cpp/include","-I/opt/gaden/third_party/libbsc",
        "/opt/build/gaden/libgaden.so","/opt/build/gaden/third_party/yaml-cpp/libyaml-cpp.a",
        "/opt/build/gaden/third_party/libbsc/libbsc.so","-lfmt","-lz",
        "-Wl,-rpath,/opt/build/gaden:/opt/build/gaden/third_party/libbsc","-o",str(lib)],check=True)
    return lib


def potential_wind(occupied):
    save=OUT/"wind-fields-fine.npz"
    if save.exists():return dict(np.load(save))
    wall=time.time();factor=1
    # Pad only the odd last dimension, then aggregate 0.20 m cells to 0.40 m.
    shape=np.array(occupied.shape)
    coarse=occupied.copy()
    fluid=~coarse;ids=np.full(fluid.shape,-1,int);ids[fluid]=np.arange(fluid.sum());N=int(fluid.sum())
    edge=np.zeros(fluid.shape,bool)
    for axis in range(3):
        sl=[slice(None)]*3;sl[axis]=0;edge[tuple(sl)]=True;sl[axis]=-1;edge[tuple(sl)]=True
    interior=fluid&~edge;idx=np.argwhere(fluid);positions=LOW+(idx+.5)*STEP*factor
    row=[];col=[];val=[];diag=np.zeros(N)
    for axis in range(3):
        a=[slice(None)]*3;b=[slice(None)]*3;a[axis]=slice(None,-1);b[axis]=slice(1,None)
        ia=ids[tuple(a)];ib=ids[tuple(b)];valid=(ia>=0)&(ib>=0)
        u=ia[valid];v=ib[valid]
        row.extend([u,v]);col.extend([v,u]);val.extend([-np.ones(len(u)),-np.ones(len(u))])
        np.add.at(diag,u,1);np.add.at(diag,v,1)
    # Weak Dirichlet boundary anchoring preserves the symmetric graph Laplacian.
    anchored=edge[fluid];diag+=anchored*8.;diag=np.maximum(diag,1.)
    row.append(np.arange(N));col.append(np.arange(N));val.append(diag)
    A=sparse.csr_matrix((np.concatenate(val),(np.concatenate(row),np.concatenate(col))),shape=(N,N))
    M=LinearOperator((N,N),matvec=lambda x:x/diag)
    basis=[];stats=[]
    for axis in range(2):
        boundary=positions[:,axis];rhs=8.*anchored*boundary
        phi,info=cg(A,rhs,x0=boundary,rtol=2e-5,atol=1e-8,maxiter=1200,M=M)
        residual=float(np.linalg.norm(A@phi-rhs)/(np.linalg.norm(rhs)+1e-12))
        scalar=np.zeros(fluid.shape);scalar[fluid]=phi
        velocity=np.zeros((*fluid.shape,3))
        for d in range(3):
            # Average the two signed face fluxes. Solid faces have zero flux.
            a=[slice(None)]*3;b=[slice(None)]*3;a[d]=slice(None,-1);b[d]=slice(1,None)
            valid=fluid[tuple(a)]&fluid[tuple(b)]
            flux=np.where(valid,(scalar[tuple(b)]-scalar[tuple(a)])/(STEP*factor),0.)
            velocity[(*a,d)]+=.5*flux;velocity[(*b,d)]+=.5*flux
        # Dirichlet boundary velocities are prescribed ambient values.
        velocity[edge&fluid]=np.eye(3)[axis]
        # Nearest coarse cell transfer; gas cells remain on the finer grid.
        fine=velocity
        fine[occupied]=0
        basis.append(fine.astype(np.float32))
        stats.append({"basis_axis":axis,"cg_info":int(info),"relative_linear_residual":residual})
        print(json.dumps({"wind_basis":axis,**stats[-1]}),flush=True)
    report={"solver":"3D harmonic potential on fluid-cell graph, no-flux solid faces, weak Dirichlet outer boundary",
            "wind_grid_m":STEP,"gas_grid_m":STEP,"fluid_unknowns":N,"wall_seconds":time.time()-wall,"linear_checks":stats,
            "limitations":["Inviscid steady potential approximation; no turbulent wakes, recirculation or buoyancy.",
                          "Conservative 0.20 m voxelization can merge gaps.","Linear residual convergence is not a physical CFD validation or mesh independence proof."]}
    (OUT/"wind-validation.json").write_text(json.dumps(report,indent=2))
    pending=save.with_name('wind-fields-fine.pending.npz')
    np.savez_compressed(pending,wx=basis[0],wy=basis[1]);pending.replace(save)
    return{"wx":basis[0],"wy":basis[1]}


class ReviewGas:
    def __init__(self,source,rate,occupied,field):
        self.lib=ct.CDLL(str(build_bridge()));ptr=ct.POINTER(ct.c_float)
        self.lib.make_review_gas.argtypes=[ct.c_float]*4+[ct.POINTER(ct.c_ubyte),ptr,ptr]
        self.lib.make_review_gas.restype=ct.c_void_p
        self.lib.advance_gaden.argtypes=[ct.c_void_p,ct.c_int];self.lib.close_gaden.argtypes=[ct.c_void_p]
        self.lib.sample_review_batch.argtypes=[ct.c_void_p,ptr,ct.c_int,ptr]
        self.occ=np.asfortranarray(occupied,dtype=np.uint8)
        self.field=np.ascontiguousarray(np.column_stack([field[:,:,:,i].ravel(order="F") for i in range(3)]),dtype=np.float32)
        self.bounds=np.array([*LOW,*(LOW+np.array(occupied.shape)*STEP),STEP],dtype=np.float32)
        self.handle=self.lib.make_review_gas(*source,rate,self.occ.ctypes.data_as(ct.POINTER(ct.c_ubyte)),
                        self.bounds.ctypes.data_as(ptr),self.field.ctypes.data_as(ptr))
        if not self.handle:raise RuntimeError("GADEN initialisation failed")
    def advance(self,steps):self.lib.advance_gaden(self.handle,int(steps))
    def sample(self,xyz):
        xyz=np.ascontiguousarray(xyz,dtype=np.float32);out=np.empty(len(xyz),np.float32);ptr=ct.POINTER(ct.c_float)
        self.lib.sample_review_batch(self.handle,xyz.ctypes.data_as(ptr),len(xyz),out.ctypes.data_as(ptr));return out
    def close(self):
        if self.handle:self.lib.close_gaden(self.handle);self.handle=None


if __name__=="__main__":
    _,o=prepare();build_bridge();potential_wind(o)
