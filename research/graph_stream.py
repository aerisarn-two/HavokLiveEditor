"""Stream an isolated HLE creature pair to local debugger clients."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import struct
import tempfile
import threading

import actors
import contact
from animation_write import AnimationWriter
from event_write import digest
from graph_trace import Graph, check_capture, graph_actor
from hkx_reload import quiet_pair
from idle_probe import builds
from preview import (CAPACITY, CONTACT, FRAME, GAME, GRAPH, GRAPH_SIGNALS, GRAPH_SIGNAL,
                     GRAPH_STRIDE, MOTION, OUT, RELOAD, ROSTER, STRIDE)
from slot import host_path
from verify import EXE, require

ACTION = {"notify":1, "hold":2, "step":3, "resume":4}


def encode(row):
    return (json.dumps(row,allow_nan=False,separators=(",",":"))+"\n").encode()


def word(session,offset):
    return struct.unpack_from("<I",session,offset)[0]


class Publications:
    """Motion reservations and signal slots can complete out of order.
    Never skip a hole in the native publication clock."""
    def __init__(self,graph,session):
        self.graph,self.session=graph,session
        self.reserved=self.signals=self.order=0
        self.open=set()
        self.pending={}

    def read(self):
        s=self.session
        count,drops=struct.unpack_from("<II",s,8)
        total,lost=struct.unpack_from("<II",s,GRAPH+8)
        require(not drops and not lost and count<=CAPACITY and total<=16384,"HLE capture overflow")
        self.open.update(range(self.reserved,count))
        self.reserved=count
        for i in tuple(self.open):
            at=MOTION+8+i*STRIDE
            if not word(s,at):
                continue
            self.open.remove(i)
            if not word(s,GRAPH+16+i*GRAPH_STRIDE):
                continue
            row=self.graph.frame(s,i)
            _,_,_,_,token,step,dt,_,_,x,y,z,*_=FRAME.unpack_from(s,at)
            require((token,step)==(row["graph"],row["step"]),"Graph and motion slot disagree")
            row.update(type="frame",dt=dt,position=[x,y,z],
                       subject=int(row["actor"],16)==word(s,ROSTER))
            self.pending[row["order"]]=row
        while self.signals<total and word(s,GRAPH_SIGNALS+self.signals*GRAPH_SIGNAL.size):
            row=self.graph.signal(s,self.signals)
            self.signals+=1
            self.pending[row["order"]]=dict(type="signal",**row)
        while self.order+1 in self.pending:
            self.order+=1
            yield self.pending.pop(self.order)


class Bridge:
    def __init__(self,graph,session):
        self.graph,self.session=graph,session
        self.records=[]
        self.serial=0
        self.pending=None
        self.latest=None
        self.clients=set()
        self.done=False

    def request(self,msg,last):
        def reject(reason):
            raise ValueError(reason)
        if not isinstance(msg,dict) or type(msg.get("id")) is not int or not last<msg["id"]<=0x7fffffff:
            reject("expected increasing positive id")
        op=msg.get("op")
        if not isinstance(op,str) or op not in ACTION:
            reject("unknown operation")
        if set(msg)!={"op","id","actor","graph"} | ({"event"} if op=="notify" else set()):
            reject("invalid fields")
        if self.done or self.latest is None or type(msg["graph"]) is not int or (
                msg["actor"],msg["graph"])!=self.latest:
            reject("stale or foreign target")
        index=0
        if op=="notify":
            events=self.graph.files[0]["events"]
            if not msg["event"] or events.count(msg["event"])!=1:
                reject("expected a unique root event")
            index=events.index(msg["event"])
        s=self.session
        if self.pending or word(s,RELOAD+4)!=self.serial:
            reject("command pending")
        self.serial+=1
        self.pending=msg
        struct.pack_into("<5I",s,RELOAD+32,int(msg["actor"],16),msg["graph"],
                         word(s,CONTACT+12)+15,ACTION[op],index)
        # Aligned sequence is published last, as in the other x64 HLE mailboxes.
        struct.pack_into("<I",s,RELOAD,self.serial)
        return dict(type="queued",id=msg["id"],serial=self.serial)

    def observe(self,row):
        if row.get("subject"):
            self.latest=(row["actor"],row["graph"]) if row["owner"]==1 and row["graph"] else None
        if row.get("kind")=="retirement" and self.latest and self.latest[1]==row["key"]:
            self.latest=None
        if row.get("kind")=="command":
            cmd=self.pending
            require(cmd and (row["actor"],row["clone"],row["before"],row["key"])==
                    (cmd["actor"],cmd["graph"],ACTION[cmd["op"]],self.serial),"Wrong command receipt")
            row.update(request=cmd,serial=self.serial,ok=bool(row["after"]))
            self.pending=None

    async def client(self,reader,writer):
        task=asyncio.current_task()
        if len(self.clients)>=8:
            writer.close()
            return
        self.clients.add(task)
        async def send():
            cursor=0
            while True:
                while cursor<len(self.records):
                    writer.write(self.records[cursor])
                    cursor+=1
                    await writer.drain()
                if self.done:
                    return
                await asyncio.sleep(.005)
        sending=asyncio.create_task(send())
        try:
            last=0
            while not sending.done():
                try:
                    line=await asyncio.wait_for(reader.readline(),.1)
                except TimeoutError:
                    continue
                if not line:
                    break
                msg=None
                try:
                    msg=json.loads(line)
                    reply=self.request(msg,last)
                    last=msg["id"]
                except (ValueError,RecursionError) as error:
                    key=msg.get("id") if isinstance(msg,dict) else None
                    reply=dict(type="error",id=key if type(key) is int else None,reason=str(error))
                writer.write(encode(reply))
                await writer.drain()
            if sending.done():
                await sending
        except (ConnectionError,ValueError):
            pass
        finally:
            sending.cancel()
            await asyncio.gather(sending,return_exceptions=True)
            writer.close()
            self.clients.discard(task)

    async def run(self,stop):
        g=self.graph
        path=g.work/"graph.sock"
        stream=Publications(g,self.session)
        with (g.work/"stream.jsonl").open("xb") as log:
            def emit(row):
                data=encode(row)
                log.write(data)
                self.records.append(data)
            emit(dict(type="hello",version=1,project=g.project,files=g.files,builds=g.hashes,
                      operations=list(ACTION),entry=g.manifest["entry"]))
            server=await asyncio.start_unix_server(self.client,path,limit=4096)
            try:
                path.chmod(0o600)
                print("Graph stream:",host_path(path),flush=True)
                while True:
                    final=stop.is_set()
                    for row in stream.read():
                        self.observe(row)
                        emit(row)
                    if final:
                        break
                    await asyncio.sleep(.004)
                complete=stream.order==word(self.session,GRAPH+4) and not self.pending
                emit(dict(type="end",clock=stream.order,complete=complete))
                self.done=True
                server.close()
                if self.clients:
                    await asyncio.wait(set(self.clients),timeout=1)
                require(complete,"Incomplete graph stream or unconfirmed input")
            finally:
                server.close()
                path.unlink(missing_ok=True)


def verify_recording(path,trace):
    """Compare every native field against the stopped game's bulk decoder."""
    rows={r["order"]:r for r in trace["frames"]+trace["signals"]}
    with path.open("rb") as stream:
        hello=json.loads(next(stream))
        require(hello["type"]=="hello" and hello["files"]==trace["files"] and
                hello["builds"]==trace["builds"],"Stream source mismatch")
        for order in range(1,trace["clock"]+1):
            row=json.loads(next(stream))
            require(all(row[k]==v for k,v in rows[order].items()),f"Stream mismatch at {order}")
        require(json.loads(next(stream))==dict(type="end",clock=trace["clock"],complete=True)
                and not stream.read(1),"Incomplete recording")


class Stream(Graph):
    def __init__(self,animation,base,work,dll,exercise):
        super().__init__(animation,None,base)
        self.clock=False
        self.work,self.dll,self.exercise=work,dll,exercise
        require(self.files[0]["path"]==self.manifest["entry"],"Expected root file first")
        if exercise:
            require(self.files[0]["events"].count(exercise)==1,"Unknown exercise event")

    def stage(self,session):
        super().stage(session)
        struct.pack_into("<I",session,GRAPH,21)
        link=GAME/"Data/SKSE/Plugins/HavokLiveEditor.dll"
        if self.dll:
            require(link.is_symlink(),"Missing sandbox plugin link")
            link.unlink()
            link.symlink_to(self.dll.resolve(strict=True))
        self.hashes=builds()
        self.hashes[link.name]=digest(link.read_bytes())

    def control(self,va,command,pointer,session):
        quiet_pair(va,command,pointer)
        stop=threading.Event()
        bridge=Bridge(self,session)
        with ThreadPoolExecutor(2) as pool:
            worker=pool.submit(asyncio.run,bridge.run(stop))
            if self.exercise:
                from graph_client import exercise
                client=pool.submit(exercise,self.work/"graph.sock",self.exercise)
            try:
                contact.run(va,command,pointer,session,False)
            finally:
                stop.set()
                worker.result()
            if self.exercise:
                client.result()

    def decode(self,session):
        trace=super().decode(session)
        trace["builds"]=self.hashes
        check_capture(trace)
        verify_recording(self.work/"stream.jsonl",trace)
        return trace


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("--actor-base")
    parser.add_argument("--graph-plugin",action="append",default=[])
    parser.add_argument("--dll",type=Path)
    parser.add_argument("--exercise",metavar="ROOT_EVENT")
    opt=parser.parse_args()
    require(os.getenv("SKYRIM_RUNTIME_LOCKED")=="1","Run through ./skyrim-session.sh")
    require(opt.project.casefold() not in ("defaultmale","defaultfemale","firstperson"),"Expected a creature")
    base=graph_actor(opt.actor_base,opt.graph_plugin,opt.project) if opt.actor_base else None
    work=Path(tempfile.mkdtemp(prefix="stream-",dir=OUT))
    print(host_path(work),flush=True)
    animation=AnimationWriter(EXE.parent/"Data",work/"history",opt.project)
    graph=Stream(animation,base,work,opt.dll,opt.exercise)
    args=argparse.Namespace(project=opt.project,creatures=None,curve_smoke=False,gallery=False,smoke=False,
        movt_smoke=False,screenshot=False,graph_smoke=None,animation_smoke=False,event_smoke=False,travel_smoke=False)
    actors.capture(args,work.name+"/trace",cold=True,animation=animation,graph=graph)


if __name__=="__main__":
    main()
