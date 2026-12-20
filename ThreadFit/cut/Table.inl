// A pattern held flat against the cutting table does not need a solver
// or a self-contact pass. The same split / seam routine works on a local
// patch of original grid cells plus a halo. A cut only subdivides cells.
namespace cut {
struct PatternBoard {
    Fabric edit;
    vector<Tri> backing;
    vector<int> first,nextFace,indices;
    int w=0,h=0,visits=0;
    double dx=0,dy=0;
    bool dirty=false;
    int cell(double v,double size,int count)const{
        return (int)max(0.,min((double)count-1,v/size));
    }
    void link(int k){
        Tri t=backing[k];
        UV c=(edit.node[t[0]].uv+edit.node[t[1]].uv+edit.node[t[2]].uv)*(1./3.);
        int a=cell(c.y,dy,h)*w+cell(c.x,dx,w);
        nextFace[k]=first[a];first[a]=k;
    }
    int init(int x,int y,float width,float height){
        if(x<1||y<1||!(width>=.01f&&height>=.01f))return -1;
        edit.table=true;
        int n=edit.grid(x,y,width,height,height,0);
        if(n<=0)return n;
        w=x;h=y;dx=width/double(x);dy=height/double(y);
        first.resize(w*h);
        for(auto &k:first)k=-1;
        backing=edit.face;nextFace.resize(backing.size());
        for(int k=0;k<(int)backing.size();k++)link(k);
        dirty=false;visits=0;
        return n;
    }
    int stroke(double ax,double ay,double bx,double by){
        if(!w||!isfinite(ax)||!isfinite(ay)||!isfinite(bx)||!isfinite(by)
           ||fabs(ax)>1000||fabs(ay)>1000||fabs(bx)>1000||fabs(by)>1000)return -10;
        int x0=max(0,cell(min(ax,bx),dx,w)-1),x1=min(w-1,cell(max(ax,bx),dx,w)+1);
        int y0=max(0,cell(min(ay,by),dy,h)-1),y1=min(h-1,cell(max(ay,by),dy,h)+1);
        // Preserve the public snapshot on a miss. No physics data is used
        // while the partial mesh is in the edit buffer.
        edit.face.clear();indices.clear();edit.totalArea=0;
        for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
            for(int i=first[y*w+x];i>=0;i=nextFace[i]){
                edit.face.push_back(backing[i]);indices.push_back(i);
                edit.totalArea+=edit.area(backing[i]);
            }
        }
        dirty=true;visits=(int)indices.size();
        edit.maxPatch=Fabric::maxT-(int)backing.size()+visits;
        int result=edit.line(ax,ay,bx,by,{1,0,0},{0,0,1},-1,-2);
        if(result<=0)return result;
        for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++)first[y*w+x]=-1;
        int count=(int)edit.face.size();
        while((int)indices.size()<count){
            indices.push_back((int)backing.size());backing.push_back({});nextFace.push_back(-1);
        }
        for(int j=0;j<count;j++){
            int k=indices[j];backing[k]=edit.face[j];link(k);
        }
        return result;
    }
    int commit(){
        if(!w)return 0;
        if(dirty){edit.face=backing;edit.rebuild();dirty=false;}
        return edit.parts;
    }
    int take(int id){
        if(id<0||commit()<=id)return -1;
        vector<int> mapping(edit.node.size(),-1);vector<Node> copy;
        double x0=1000,x1=-1000,y0=1000,y1=-1000;
        for(int k=0;k<(int)edit.node.size();k++)if(edit.part[k]==id){
            const auto q=edit.node[k].uv;
            x0=min(x0,q.x);x1=max(x1,q.x);y0=min(y0,q.y);y1=max(y1,q.y);
            mapping[k]=(int)copy.size();copy.push_back(edit.node[k]);
        }
        // Choose two high, well separated support vertices rather than
        // fixing an entire row. Never duplicate an uncut reference mesh.
        double best[2]={1.e20,1.e20};
        int a[2]={-1,-1};
        for(int k=0;k<(int)copy.size();k++){
            Node &b=copy[k];auto uv=b.uv;
            b.pin=0;b.v={};b.p={(float)(uv.x-(x0+x1)*.5),0,(float)(uv.y-y1+1.65)};
            for(int i=0;i<2;i++){
                double tx=(i?x1:x0)-uv.x,ty=y1-uv.y;
                double s=tx*tx+1.8*ty*ty;
                if(s<best[i]){best[i]=s;a[i]=k;}
            }
        }
        if(copy.size()<3||a[0]<0||a[1]<0)return -1;
        if(a[0]==a[1]){
            double best=-1;
            for(int k=0;k<(int)copy.size();k++)if(k!=a[0]){
               auto d=copy[k].uv-copy[a[0]].uv;
               double s=fabs(d.x)-.45*fabs(d.y);
               if(s>best){best=s;a[1]=k;}
            }
        }
        copy[a[0]].pin=copy[a[1]].pin=1;
        fab.lift();fab.tool.strokes=0;fab.sharedChart=true;fab.grip={};
        fab.elapsed=fab.peak=0;fab.lips.clear();fab.node=copy;fab.face.clear();
        for(Tri t:backing)if(mapping[t[0]]>=0)
            fab.face.push_back({mapping[t[0]],mapping[t[1]],mapping[t[2]]});
        fab.rebuild();
        return (int)copy.size();
    }
};
static PatternBoard table;
}
API(cut_table) int cut_table(int cols,int rows,float width,float height){return cut::table.init(cols,rows,width,height);}
API(table_line) int table_line(float x0,float y0,float x1,float y1){return cut::table.stroke(x0,y0,x1,y1);}
API(table_commit) int table_commit(){return cut::table.commit();}
API(table_take) int table_take(int id){return cut::table.take(id);}
API(table_count) int table_count(int k){
    auto& b=cut::table;
    if(k==7)return b.visits;
    if(b.dirty)return -1;
    auto& f=b.edit;
    switch(k){
      case 0:return (int)f.node.size();case 1:return (int)f.face.size();
      case 2:return f.parts;case 4:return f.edges;case 5:return (int)f.borders.size();
      case 6:return f.revision;
    }
    return 0;
}
API(table_view) const void* table_view(int k){
    auto& b=cut::table;
    if(b.dirty||!b.w)return nullptr;
    auto& f=b.edit;
    switch(k){
        case 1:return f.coords.data();case 2:return f.face.data();case 3:return f.part.data();
        case 4:return f.borders.data();
    }
    return nullptr;
}
