// NativeAOT acceptance test. Copy the archive into a new disposable profile
// before making any save request; never point the editor at the input folder.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <atomic>
#include <thread>
#include <vector>
#include <stdexcept>

extern "C" void HleRun(void*,const wchar_t*,const wchar_t*);
namespace fs=std::filesystem;
using namespace std;
constexpr size_t control=113509444, done=2654556, animation=18040904, command=68912004, reload=34819760;

int wmain(int argc,wchar_t** argv)
{
    if (argc!=2) return 2;
    auto root=fs::temp_directory_path()/("HLE-test-"+to_string(GetCurrentProcessId())+"-"+to_string(GetTickCount64()));
    if (!fs::create_directory(root)) return 3;
    auto data=root/"Data";
    fs::create_directory(data);
    fs::copy_file(argv[1],data/"Skyrim - Animations.bsa");
    int step=0;
    for (int mode : {1,5,2,5,2,5,3,5,4,6,5,6,5,6,6,5,6,6,1,5}) {
        auto folder=root/to_string(++step);
        fs::create_directory(folder);
        constexpr size_t graph=control+688;
        vector<uint32_t> words((control+1280)/4);
        auto p=reinterpret_cast<char*>(words.data());
        auto word=[&](size_t offset){ return atomic_ref(words.at(offset/4)); };
        auto wait=[&](size_t offset,int wanted) {
            for (int n=0;n<1500;n++) {
                if (word(offset)==wanted) return;
                if (word(control)==4 || word(offset)==4 ||
                    (offset==control+1020 && word(offset)==1)) break;
                Sleep(20);
            }
            cerr<<mode<<" failed @"<<offset<<" "<<(p+control+168)<<" "<<(p+animation+284)<<" "<<(p+command+16)<<" "<<(p+graph+76)<<"\n";
            if (offset==control+1020) cerr<<"FBX "<<word(offset).load()<<": "<<p+offset+4<<endl;
            exit(4);
        };
        thread run([&]{ HleRun(p,data.c_str(),folder.c_str()); });
        wait(control,1);
        const bool dog=step==19;
        strcpy_s(p+control+8,32,dog ? "DogProject" : "HorseProject");
        strcpy_s(p+control+40,128,"Attack2");
        word(control+4)=mode;
        word(control)=2;
        wait(control,mode==5 ? 5 : 3);
        if (mode==1) {
            if (fs::file_size(folder/"hle-markers.bin")!=592) exit(27);
            constexpr size_t b=17176964;
            ifstream f(folder/"hle-curves.bin",ios::binary);
            f.seekg(4);
            for (;;) {
                char text[64]; unsigned state,heading,n;
                f.read(text,64).read(reinterpret_cast<char*>(&state),4)
                    .read(reinterpret_cast<char*>(&heading),4).read(reinterpret_cast<char*>(&n),4);
                if (!f || n>512) exit(12);
                vector<unsigned> points(n*2);
                f.read(reinterpret_cast<char*>(points.data()),8*n);
                if (state!=(dog ? 30 : 60) || heading!=0) continue;
                strcpy_s(p+b+8,32,p+control+8);
                word(b+40)=state;
                const unsigned point=dog ? 4 : 12;
                word(b+48)=point;
                word(b+56)=points.at(point*2);
                word(b+60)=points.at(point*2+1);
                word(b+64)=bit_cast<unsigned>(dog ? 71.2f : 270.f);
                word(b)=2;
                wait(b,3);
                if (!fs::exists(data/"meshes/speeddatasinglefile.txt")) exit(13);
                break;
            }
        }
        if (mode==2) {
            ifstream f(folder/"hle-animation.bin",ios::binary);
            f.seekg(40);
            for (int i=0;;i++) {
                char name[128]; int header[8];
                f.read(name,128).read(reinterpret_cast<char*>(header),32);
                if (!f) exit(5);
                if (string(name)=="Attack2") {
                    word(animation+8)=i;
                    word(animation+20)=bit_cast<unsigned>(1.f);
                    word(animation+24)=bit_cast<unsigned>(.75f);
                    if (step==5) {
                        f.seekg(3*520,ios::cur);
                        int before;
                        f.read(name,128).read(reinterpret_cast<char*>(&before),4);
                        if (!f || string(name)!="HitFrame") exit(14);
                        word(animation+12)=2;
                        word(animation+16)=3;
                        word(animation+20)=before;
                        word(animation+24)=bit_cast<unsigned>(.9f);
                    }
                    word(animation)=2;
                    wait(animation,3);
                    if (!fs::exists(data/"meshes/animationdatasinglefile.txt")) exit(6);
                    if (step==5 && !fs::exists(data/"meshes/actors/horse/animations/attack2.hkx")) exit(15);
                    break;
                }
                f.seekg(520LL*header[5]+16LL*header[6]+20LL*header[7],ios::cur);
            }
        }
        if (mode==3) {
            constexpr size_t b=34818536;
            word(b+8)=0xff000800;
            word(b+24)=1;
            word(b+32)=1;
            strcpy_s(p+b+40,32,"HorseProject");
            strcpy_s(p+b+72,128,"FullCharacter.txt");
            strcpy_s(p+b+200,128,"attackStart_Attack2");
            strcpy_s(p+b+328,512,"None");
            word(b)=2;
            wait(b,3);
            if (!fs::exists(data/"meshes/animationsetdatasinglefile.txt")) exit(16);
        }
        if (mode==5)
            for (auto& f:fs::recursive_directory_iterator(data/"meshes")) if (f.is_regular_file()) exit(7);
        if (mode==6) {
            auto dir=data/"meshes/actors/horse/behaviors";
            auto entry=dir/"horsebehavior.hkx",child=dir/"hleprobe.hkx";
            ifstream f(folder/"hle-graph.bin",ios::binary);
            unsigned count=0;
            f.read(reinterpret_cast<char*>(&count),4);
            if (!f || count!=(step==15 ? 2 : 1) || word(graph+4)!=(step!=15)) exit(20);
            if (step>=17) {
                word(graph+8)=2;
                word(graph)=5;
                wait(graph,6);
                if (step==18) word(graph)=7;
                word(done)=1;
                if (step==18) {
                    Sleep(100);
                    if (word(graph)!=7 || !fs::exists(child)) exit(28);
                    word(graph)=8;
                }
                wait(graph,1);
                for (auto& f:fs::recursive_directory_iterator(data/"meshes")) if (f.is_regular_file()) exit(29);
            } else if (step!=15) {
                word(graph+8)=(step-10)/2;
                if (step==10) {
                    auto clip=dir.parent_path()/"animations/attack2.hkx";
                    fs::create_directories(clip.parent_path());
                    ofstream(clip)<<"external";
                    word(graph)=5;
                    wait(graph,4);
                    if (fs::exists(dir/"hle01behavior.hkx") || fs::exists(entry) || fs::file_size(clip)!=8) exit(26);
                    fs::remove(clip);
                }
                word(graph)=5;
                wait(graph,6);
                if (!fs::exists(dir/"hle01behavior.hkx") || !fs::exists(dir.parent_path()/"hle01project.hkx") ||
                    !fs::exists(dir.parent_path()/"characters/hle01.hkx") ||
                    fs::exists(child)!=(step==14) || fs::exists(entry)) exit(24);
                word(graph)=7;
                word(graph)=8;
                wait(graph,1);
                for (auto& f:fs::recursive_directory_iterator(data/"meshes")) if (f.is_regular_file()) exit(25);
                strcpy_s(p+graph+12,64,"HitFrame");
                word(graph)=2;
                wait(graph,4);
                if (fs::exists(entry) || fs::exists(child)) exit(21);
                strcpy_s(p+graph+12,64,"HLE_Kick");
                if (step==14) {
                    fs::create_directories(dir);
                    ofstream(child)<<"external";
                    word(graph)=2;
                    wait(graph,4);
                    if (fs::exists(entry) || fs::file_size(child)!=8) exit(22);
                    fs::remove(child);
                }
                word(graph)=2;
                wait(graph,3);
                if (!fs::exists(entry) || fs::exists(child)!=(step==14)) exit(23);
            }
        }
        if (mode==4) {
            ifstream f(folder/"hle-reload.bin",ios::binary);
            uint32_t spec[12];
            f.read(reinterpret_cast<char*>(spec),sizeof(spec));
            const auto frames=word(control+680).load();
            if (!frames || !f) exit(8);
            // Stand in for the live, in-engine sample batch with identity transforms.
            auto t=reinterpret_cast<float*>(p+reload+32);
            for (uint32_t j=0;j<frames*spec[5];j++,t+=12) t[7]=t[8]=t[9]=t[10]=1;
            word(control+684)=frames;
            wait(control+680,0);
            auto working=fs::directory_iterator(root/"Work")->path();
            auto size=fs::file_size(working);
            constexpr size_t exchange=control+1020;
            word(exchange)=2;
            wait(exchange,4);
            auto fbx=fs::path(working).replace_extension(".fbx");
            auto copyFbx=folder/"test.fbx";
            fs::copy_file(fbx,copyFbx);
            fs::resize_file(fbx,12);
            word(exchange)=3;
            wait(exchange,4);
            if (word(reload) || fs::file_size(working)!=size) exit(30);
            fs::copy_file(copyFbx,fbx,fs::copy_options::overwrite_existing);
            word(exchange)=3;
            wait(exchange,4);
            if (word(reload)!=1) { cerr<<(p+exchange+4); exit(32); }
            wait(reload,1);
            if (word(reload+8)!=1) { cerr<<(p+command-160); exit(9); }
            word(reload+4)=1;
            // An editor may truncate the file before rewriting it. A rejected
            // refresh must neither authorize a save nor poison the next edit.
            auto copy=folder/"template.hkx";
            fs::copy_file(working,copy);
            fs::resize_file(working,64);
            wait(reload,2);
            if (word(reload+8)!=2) exit(17);
            word(reload+4)=2;
            word(command+4)=1;
            word(command)=2;
            wait(command,4);
            auto saved=data/"meshes/actors/horse/animations/attack2.hkx";
            if (fs::exists(saved)) exit(18);
            word(command)=1;
            fs::copy_file(copy,working,fs::copy_options::overwrite_existing);
            wait(reload,3);
            if (word(reload+8)!=1) exit(19);
            word(reload+4)=3;
            word(exchange)=3;
            wait(exchange,4);
            if (word(reload)!=3 || !strstr(p+exchange+4,"HKX revision changed")) exit(31);
            word(command+4)=3;
            word(command)=2;
            wait(command,3);
            if (fs::file_size(saved)!=size) exit(10);
            word(command)=5;
            wait(command,6);
            if (fs::exists(saved)) exit(11);
        }
        word(done)=1;
        run.join();
        cout<<"Passed mode "<<mode<<endl;
    }
    fs::remove_all(root);
}
