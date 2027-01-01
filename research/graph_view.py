"""Visual HLE graph debugger. Open a live graph.sock or a saved stream.jsonl."""
import argparse
from bisect import bisect_left
from pathlib import Path
import queue
import struct
import threading
import tkinter as tk
from tkinter import ttk

from graph_client import Client


def value(kind,bits):
    fmt={0:"?",1:"b",2:"h",3:"i",4:"f"}.get(kind)
    if not fmt:
        return f"slot {bits}"
    result=struct.unpack_from("<"+fmt,struct.pack("<I",bits))[0]
    return f"{result:.6g}" if kind==4 else str(result)


def table(parent,columns):
    panel=ttk.Frame(parent)
    tree=ttk.Treeview(panel,columns=list(columns),show="headings",selectmode="browse",height=6)
    for key,width in columns.items():
        tree.heading(key,text=key,anchor="w")
        tree.column(key,width=width,minwidth=38,stretch=width>=105)
    bar=ttk.Scrollbar(panel,command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y")
    tree.pack(fill="both",expand=True)
    tree.tag_configure("change",foreground="#b24718")
    tree.tag_configure("clip",foreground="#00776d")
    parent.add(panel,weight=1)
    return tree


class Viewer:
    def __init__(self,root,client):
        self.root,self.client=root,client
        self.frames,self.orders,self.signals={}, {}, {}
        self.follow=True
        self.index=self.order=0
        self.live=client.socket is not None
        self.inbox=queue.SimpleQueue()
        root.title("HLE  /  Graph debugger")
        root.geometry("1160x760")
        root.minsize(910,570)
        head=ttk.Frame(root,padding=8)
        head.pack(fill="x")
        self.actor=ttk.Combobox(head,state="readonly",width=22)
        self.actor.pack(side="left")
        self.actor.bind("<<ComboboxSelected>>",lambda _:self.seek(None))
        for label,move in (("◀",-1),("▶",1),("Latest",None)):
            ttk.Button(head,text=label,width=6,command=lambda m=move:self.seek(m)).pack(side="left")
        self.event=ttk.Combobox(head,state="readonly",width=25)
        self.event.pack(side="left",padx=8)
        self.buttons=[]
        for op in ("notify","hold","step","resume"):
            b=ttk.Button(head,text=op.title(),width=7,command=lambda o=op:self.send(o))
            b.pack(side="left")
            b.state(["disabled"])
            self.buttons.append(b)
        self.title=ttk.Label(root,padding=(10,5),text="Waiting for source index…")
        self.title.pack(fill="x")
        self.timeline=tk.Canvas(root,bg="#14202d",height=130,highlightthickness=0)
        self.timeline.pack(fill="x",padx=8)
        self.timeline.bind("<Button-1>",self.scrub)
        self.timeline.bind("<B1-Motion>",self.scrub)
        self.timeline.bind("<Configure>",lambda _:self.draw())
        self.overview=tk.Canvas(root,bg="#26394a",height=26,highlightthickness=0)
        self.overview.pack(fill="x",padx=8,pady=2)
        self.overview.bind("<Button-1>",self.navigate)
        self.overview.bind("<B1-Motion>",self.navigate)
        self.status=ttk.Label(root,padding=8,text="Click a lane to inspect history. Latest follows the current graph.")
        self.status.pack(side="bottom",fill="x")
        body=ttk.Panedwindow(root,orient="vertical")
        body.pack(fill="both",expand=True,padx=8,pady=4)
        top=ttk.Panedwindow(body,orient="horizontal")
        body.add(top,weight=2)
        self.nodes=table(top,{"Behavior":145,"Machine / clip":185,"State / binding":185,"Seconds":82,"Clone":64})
        self.words=table(top,{"Variable":160,"Value":108})
        self.log=table(body,{"Order":70,"Draw":55,"Kind":85,"Behavior":155,"Signal":292,"Result":165})
        self.log.bind("<<TreeviewSelect>>",self.jump)
        threading.Thread(target=self.read,daemon=True).start()
        self.poll()

    def read(self):
        try:
            for row in self.client:
                self.inbox.put(row)
                if row["type"]=="end":
                    return
            raise EOFError("Stream closed without end record")
        except (OSError,ValueError,EOFError) as error:
            self.inbox.put(dict(type="end",complete=False,reason=str(error)))

    def receive(self,r):
        kind=r["type"]
        if kind=="hello":
            if r["version"]!=1:
                raise ValueError("Unsupported graph protocol")
            self.root.title(f'HLE  /  {r["project"]}  /  {"Live" if self.live else "Replay"}')
            self.files=[{}]+r["files"]
            self.sources=[({}, {})]+[(f,n) for f in r["files"] for n in f["nodes"]]
            self.event.configure(values=sorted(set(self.files[1]["events"])-{""}))
        elif kind=="end":
            self.live=False
            complete=r["complete"] and r.get("clock")==self.order
            self.status.configure(text=f'{self.order} records  ·  '+("End of capture" if complete else
                "Incomplete stream: "+r.get("reason","check publication order")))
        elif kind=="error":
            self.status.configure(text=r["reason"])
        elif kind=="queued":
            self.status.configure(text=f'Command {r["serial"]} queued')
        else:
            if r["order"]!=self.order+1:
                raise ValueError("Missing or repeated native record")
            self.order=r["order"]
            actor=r["actor"]
            if kind=="signal":
                self.signals.setdefault(actor,[]).append(r)
                if r["kind"]=="command":
                    self.status.configure(text=f'Command {r["serial"]}  ·  {r["request"]["op"]}  ·  '+
                                          ("accepted" if r["ok"] else "rejected"))
                return
            if actor not in self.frames:
                self.frames[actor]=[r]
                self.orders[actor]=[]
                self.actor.configure(values=[a+("   A" if fs[0]["subject"] else "   B")
                                             for a,fs in self.frames.items()])
                if r["subject"] or not self.actor.get():
                    self.actor.current(len(self.frames)-1)
            else:
                self.frames[actor].append(r)
            self.orders[actor].append(self.order)

    def poll(self):
        for i in range(500):
            try:
                row=self.inbox.get_nowait()
            except queue.Empty:
                break
            try:
                self.receive(row)
            except (ValueError,KeyError) as error:
                self.receive(dict(type="end",complete=False,reason=str(error)))
                self.draw()
                return
            if row["type"]=="end":
                self.draw()
                return
        if i:
            self.draw()
        self.root.after(35,self.poll)

    def selected(self):
        return self.actor.get()[:8]

    def seek(self,move):
        self.follow=move is None
        if not self.follow:
            self.index+=move
        self.draw()

    def jump(self,_):
        if self.log.selection():
            order=int(self.log.selection()[0])
            self.index=bisect_left(self.orders[self.selected()],order)
            self.seek(0)

    def scrub(self,event):
        if self.frames:
            self.index=round(self.start+(event.x-196)/self.scale)
            self.seek(0)

    def navigate(self,event):
        if self.frames:
            last=len(self.frames[self.selected()])-1
            self.index=round(last*event.x/max(1,self.overview.winfo_width()-1))
            self.seek(0)

    def send(self,op):
        frame=self.frames[self.selected()][-1]
        if not (self.live and self.follow and frame["subject"]):
            return
        try:
            self.client.send(frame,op,**({"event":self.event.get()} if op=="notify" else {}))
        except OSError as error:
            self.status.configure(text=str(error))

    def draw(self):
        actor=self.selected()
        if not actor:
            return
        frames=self.frames[actor]
        last=len(frames)-1
        self.index=last if self.follow else min(last,max(0,self.index))
        f=frames[self.index]
        for button in self.buttons:
            button.state(["!disabled" if self.live and self.follow and f["subject"] else "disabled"])
        self.title.configure(text=f'{"Latest" if self.follow else "History"}    {actor}:G{f["graph"]}    '
            f'Step {f["step"]}    Draw {f["draw"]}    Order {f["order"]}    Δ {1000*f["dt"]:.3f} ms    '
            f'Position {", ".join(f"{p:.1f}" for p in f["position"])}    Omitted {f["omitted"]}')
        self.lanes(frames)
        previous=frames[max(0,self.index-1)]
        if previous["graph"]!=f["graph"]:
            previous=f
        prior={n["clone"]:n["value"] for n in previous["nodes"]}
        trees=self.nodes,self.words,self.log
        scroll=[tree.yview()[0] for tree in trees]
        for tree in trees:
            tree.delete(*tree.get_children())
        for n in reversed(f["nodes"]):
            if n["kind"] not in (1,2):
                continue
            src,node=self.sources[n["source"]]
            states=(node.get("details") or {}).get("states",[])
            label=next((s["name"] for s in states if s["id"]==n["value"]),"")
            tag="change" if prior.get(n["clone"])!=n["value"] else "clip" if n["kind"]==2 else ""
            self.nodes.insert("","end",values=(src.get("name","?"),node.get("name","?"),
                f'{label} [{n["value"]}]',f'{n["time"]:.5f}',n["clone"]),tags=(tag,))
        for spec,bits,old in zip(self.files[f["owner"]].get("variables",[]),f["words"],
                                 previous["words"]+[None]*len(f["words"])):
            self.words.insert("","end",values=(spec["name"],value(spec["type"],bits)),
                              tags=("change" if bits!=old else "",))
        signals=self.signals.get(actor,[])
        bar=self.overview
        bar.delete("all")
        dx=(bar.winfo_width()-1)/max(1,last)
        bar.create_rectangle(self.start*dx,0,(self.start+180)*dx,26,fill="#496075",outline="")
        for s in signals:
            if s["kind"]=="event" and s["before"]!=s["after"]:
                x=bisect_left(self.orders[actor],s["order"])*dx
                bar.create_line(x,4,x,22,fill="#ffc07b",width=2)
        bar.create_line(self.index*dx,0,self.index*dx,26,fill="white",width=3)
        end=bisect_left(signals,f["order"],key=lambda s:s["order"])
        for s in reversed(signals[max(0,end-80):end]):
            k=s["kind"]
            result=f'{s["before"]} → {s["after"]}'
            if k=="blend":
                result=f'weight {s["weight"]:.4f}'
            if k=="condition":
                result=str(bool(s["key"]))
            if k=="command":
                result=f'{s["request"]["op"]}: {s["ok"]}'
            if k=="control":
                result=f'Δ {s["weight"]:.5f}'
            self.log.insert("","end",iid=str(s["order"]),values=(s["order"],s["draw"],k,
                self.files[s["owner"]].get("name","?"),s["name"],result),
                tags=("change" if k=="event" and s["before"]!=s["after"] else "",))
        for tree,offset in zip(trees,scroll):
            tree.yview_moveto(offset)

    def lanes(self,frames):
        canvas=self.timeline
        canvas.delete("all")
        width=canvas.winfo_width()
        self.start=max(0,min(self.index-90,len(frames)-180))
        self.scale=max(1,(width-200)/180)
        rows={}
        for i,f in enumerate(frames[self.start:self.start+180]):
            x=196+self.scale*i
            if not f["dt"]:
                canvas.create_rectangle(x,0,x+self.scale,130,fill="#593e33",outline="")
            for n in f["nodes"]:
                if n["kind"]!=2:
                    continue
                key=(n["source"],n["value"])
                if key not in rows:
                    rows[key]=len(rows)
                row=rows[key]
                if row>=5:
                    continue
                y=9+24*row
                canvas.create_rectangle(x,y,x+self.scale,y+15,outline="",
                    fill=("#41c7ad","#7aaaea","#e1a95e","#b995dd","#ee8383")[row])
        for (src,binding),i in list(rows.items())[:5]:
            name=self.sources[src][1].get("name","?")
            canvas.create_text(10,16+i*24,text=f"{binding}   {name[:21]}",anchor="w",fill="#e1edf7")
        x=196+(self.index-self.start)*self.scale
        canvas.create_line(x,0,x,130,fill="white",width=2)
        if len(rows)>5:
            canvas.create_text(width-10,119,text=f"+{len(rows)-5} more",anchor="e",fill="white")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    with Client(parser.parse_args().path) as client:
        window=tk.Tk()
        Viewer(window,client)
        window.mainloop()
