"""Read a live HLE graph socket or replay its JSONL recording."""
import argparse
import json
from pathlib import Path
import socket


class Client:
    def __init__(self,path):
        self.socket=None
        self.serial=0
        if path.is_socket():
            self.socket=socket.socket(socket.AF_UNIX)
            self.socket.connect(str(path))
            self.reader=self.socket.makefile("rb")
        else:
            self.reader=path.open("rb")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        if self.socket:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.socket.close()
        self.reader.close()

    def __iter__(self):
        for line in self.reader:
            row=json.loads(line)
            yield row
            if row["type"]=="end":
                break

    def send(self,frame,op,**params):
        if not self.socket:
            raise ValueError("Recording is read-only")
        self.serial+=1
        msg=dict(id=self.serial,op=op,actor=frame["actor"],graph=frame["graph"],**params)
        self.socket.sendall((json.dumps(msg)+"\n").encode())
        return self.serial


def exercise(path,event):
    """Round trip via the same socket as an external debugger."""
    import time
    deadline=time.monotonic()+10
    while not path.is_socket():
        if time.monotonic()>deadline:
            raise TimeoutError("Missing debugger socket")
        time.sleep(.005)
    phase="start"
    commands=[]
    held=steps=peer=0
    with Client(path) as client:
        for row in client:
            if row["type"]=="error":
                raise RuntimeError(row)
            if row.get("kind")=="command":
                commands.append(row)
                print("Receipt:",row,flush=True)
                if not row["ok"]:
                    raise RuntimeError("Command rejected")
                phase=row["request"]["op"]
            if row["type"]!="frame":
                continue
            if not row["subject"]:
                if row["dt"]>0 and phase in ("hold","step"):
                    peer+=1
                continue
            if phase=="start" and row["owner"]==1 and row["step"]>=3:
                client.send(row,"notify",event=event)
            elif phase=="notify" and row["draw"]>=commands[-1]["draw"]+9:
                client.send(row,"hold")
            elif phase=="hold" and row["dt"]==0:
                held+=1
                if held<5:
                    continue
                client.send(row,"step")
            elif phase=="step":
                if row["dt"]>0:
                    steps+=1
                    continue
                if not steps:
                    continue
                client.send(row,"resume")
            elif phase=="resume" and row["dt"]>0:
                if peer and steps==1:
                    print(f"Clock: {held} held, {steps} step, {peer} positive peer updates, resumed",flush=True)
                    return
                break
            else:
                continue
            phase="waiting"
    raise RuntimeError(f"Unverified clock exercise: {phase}, {held}, {steps}, {peer}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--exercise",metavar="ROOT_EVENT")
    opt=parser.parse_args()
    if opt.exercise:
        return exercise(opt.path,opt.exercise)
    with Client(opt.path) as client:
        for row in client:
            if row["type"]=="hello":
                print(row["project"],row["entry"])
                nodes=[None]+[n["name"] for f in row["files"] for n in f["nodes"]]
            elif row["type"]=="frame":
                active=[f'{nodes[n["source"]]}:{n["value"]}@{n["time"]:.3f}'
                        for n in row["nodes"] if n["kind"] in (1,2)]
                print(f'{row["order"]} {row["actor"]}:G{row["graph"]} #{row["step"]}',*active)
            elif row.get("kind")!="blend":
                print(row)


if __name__=="__main__":
    main()
