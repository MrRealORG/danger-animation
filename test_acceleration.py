"""Host checks for the CUDA upload cache and preorder traversal, no CUDA device needed."""
import subprocess,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent
class Acceleration(unittest.TestCase):
    def test_native_contracts(self):
        cuda=(ROOT/'native/gpu.cu').read_text()
        cache=cuda[cuda.index('struct UploadCache'):cuda.index('// CPU poses and sorts')]
        source=r"""
#include "dimensions.cpp"
#include <cassert>
static int uploads;
#define CK(x) do{x;}while(0)
static void cudaMemcpy(void*d,const void*s,size_t n,int){++uploads;memcpy(d,s,n);}
constexpr int cudaMemcpyHostToDevice=0;
"""+cache+r"""
int main(){
    UploadCache c;
    uint8_t dest[8]{},src[]={1,2,3,4};
    assert(c.update(dest,src,4)&&c.update(dest,src,4)&&uploads==1);
    assert(c.update(dest,src,4,4)&&uploads==2);
    src[2]=9;
    assert(c.update(dest,src,4,4)&&dest[6]==9&&dest[2]==3&&uploads==3);
    hd::Scene s;
    hd::tree7(s);assert(s.nodes.empty());
    for(int i=0;i<300;i++){
        hd::Part p{};
        p.pos={float(i%15),float(i%8),float(i%13)};
        p.ax[0]={1,0,0};p.ax[1]={0,1,0};p.ax[2]={0,0,1};
        p.h={.27f,.3f,.4f};s.parts.push_back(p);
    }
    hd::tree7(s);
    assert(s.nodes.front().next==int(s.nodes.size()));
    for(int j=0;j<1000;j++){
        V o{float(j%49)*.31f,float(j%37)*.22f,-2},d{0,0,1};
        auto hit=[&](V pos,V half){int a=-1;float t;return ::slab(pos-o,d,half,300.f,t,a);};
        vector<int> expected,actual;
        for(int i=0;i<int(s.parts.size());i++)if(hit(s.parts[i].pos,s.parts[i].h))expected.push_back(i);
        for(int k=0;k<int(s.nodes.size());){
            auto &n=s.nodes[k];assert(n.next>k&&n.next<=int(s.nodes.size()));
            if(!hit(n.c,n.h)){k=n.next;continue;}
            ++k;
            for(int q=n.a;q<n.b;q++){
                int i=s.order[q];if(hit(s.parts[i].pos,s.parts[i].h))actual.push_back(i);
            }
        }
        sort(actual.begin(),actual.end());assert(actual==expected);
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'native-check'
            subprocess.run(['g++','-std=c++17','-fopenmp','-I',str(ROOT/'native'),'-x','c++','-','-o',str(exe)],input=source,text=True,check=True)
            subprocess.run([str(exe)],check=True)
