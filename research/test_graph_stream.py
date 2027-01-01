import asyncio
import json
import mmap
from pathlib import Path
import struct
import tempfile
import threading
import unittest

from graph_stream import Bridge, Publications, Stream, encode
from preview import (FRAME, GRAPH, GRAPH_FRAME, GRAPH_SIGNAL, GRAPH_SIGNALS, MOTION,
                     RELOAD, ROSTER)


class GraphSocketTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.graph=Stream.__new__(Stream)
        self.graph.work=Path(work.name)
        self.graph.files=[{"events":["a","b","b"]}]
        self.graph.manifest={"entry":"a.hkx"}
        self.graph.hashes={}
        self.graph.project="Fixture"
        self.memory=mmap.mmap(-1,GRAPH_SIGNALS+GRAPH_SIGNAL.size)
        self.addCleanup(self.memory.close)
        struct.pack_into("<I",self.memory,8,1)
        struct.pack_into("<I",self.memory,ROSTER,42)
        GRAPH_FRAME.pack_into(self.memory,GRAPH+16,1,42,12,30,51,1,0,0,0)

    def publish(self):
        FRAME.pack_into(self.memory,MOTION+8,1,0,0,0,12,30,.02,0,0,1,2,3,0,0)

    def test_graph_rng_preserves_unsigned_words(self):
        GRAPH_SIGNAL.pack_into(self.memory,GRAPH_SIGNALS,1,42,51,26,1,12,30,-1,-2147483648,0,0,b"Graph RNG")
        row=self.graph.signal(self.memory,0)
        self.assertEqual((row["kind"],row["clone"],row["key"],row["before"],row["after"]),
                         ("randomState",12,30,0xffffffff,0x80000000))

    def test_motion_publish_after_later_signal(self):
        stream=Publications(self.graph,self.memory)
        struct.pack_into("<II",self.memory,GRAPH+4,2,1)
        GRAPH_SIGNAL.pack_into(self.memory,GRAPH_SIGNALS,2,42,51,1,1,5,0,1,2,0,0,b"a")
        self.assertEqual(list(stream.read()),[])
        self.publish()
        frame,event=stream.read()
        self.assertEqual((frame["step"],frame["position"],event["after"]),(30,[1,2,3],2))
        self.assertEqual(list(stream.read()),[])

    async def test_disconnect_pending_and_reconnect(self):
        self.publish()
        struct.pack_into("<I",self.memory,GRAPH+4,1)
        stop=threading.Event()
        bridge=Bridge(self.graph,self.memory)
        server=asyncio.create_task(bridge.run(stop))
        path=self.graph.work/"graph.sock"
        async with asyncio.timeout(3):
            while not path.exists():
                await asyncio.sleep(.005)
            reader,writer=await asyncio.open_unix_connection(path)
            self.assertEqual(json.loads(await reader.readline())["version"],1)
            frame=json.loads(await reader.readline())
            req=dict(id=1,actor=frame["actor"],graph=frame["graph"],op="notify",event="a")
            for change in (dict(graph=13),dict(actor="0000002B"),dict(event="b"),dict(op="run")):
                writer.write(encode(req|change))
                self.assertEqual(json.loads(await reader.readline())["type"],"error")
            writer.write(encode(req)+encode(req|dict(id=2)))
            self.assertEqual(json.loads(await reader.readline())["serial"],1)
            self.assertEqual(json.loads(await reader.readline())["type"],"error")
            self.assertEqual(struct.unpack_from("<5I",self.memory,RELOAD+32),(42,12,15,1,0))
            writer.close()
            await writer.wait_closed()
            GRAPH_SIGNAL.pack_into(self.memory,GRAPH_SIGNALS,2,42,53,25,1,12,1,1,1,0,0,b"Stream")
            struct.pack_into("<II",self.memory,GRAPH+4,2,1)
            reader,writer=await asyncio.open_unix_connection(path)
            hello,previous,receipt=[json.loads(await reader.readline()) for _ in range(3)]
            self.assertEqual(previous,frame)
            self.assertEqual(receipt["request"],req)
            stop.set()
            self.assertTrue(json.loads(await reader.readline())["complete"])
            writer.close()
            await writer.wait_closed()
            await server
