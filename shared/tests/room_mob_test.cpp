#include <cassert>
#include <cstdio>
#include "../scene/onp_room.h"
#include "../scene/onp_spot.h"
using namespace onp;
int main(int argc, char** argv) {
    assert(argc == 2);
    std::string root(argv[1]);
    for (auto id : {"30010", "40009"}) {
        auto dir = root+"/home_000_01_shrine_0201";
        auto data=loadSpotData(dir+"/"+id+"/spot.json");
        auto room=loadRoom(dir+"/room.glb",roomMatrix(data),data.roomNodes);
        int mobs=0, all=0, without=0, charsOff=0;
        for(auto &mesh:room.meshes){
            if(mesh.isMob) ++mobs;
            if(meshVisible(mesh,true,false)) ++all;
            if(meshVisible(mesh,true,true)) ++without;
            if(meshVisible(mesh,false,false)) ++charsOff;
        }
        assert(mobs>0 && all==(int)room.meshes.size() && without==all-mobs && charsOff==without);
        printf("%s mobs=%d all=%d filtered=%d PASS\n",id,mobs,all,without);
    }
    auto other=root+"/home_001_mygo_04_cafeback_0101";
    auto index=loadSpotIndex(root+"/index.json");
    for(auto &e:index) if(e.dir.rfind("home_001_mygo_04_cafeback_0101/",0)==0){
        auto d=loadSpotData(root+"/"+e.dir+"/spot.json");
        auto room=loadRoom(other+"/room.glb",roomMatrix(d),d.roomNodes);
        for(auto &mesh:room.meshes) assert(!mesh.isMob);
    }
}
