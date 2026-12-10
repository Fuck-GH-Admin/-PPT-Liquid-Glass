"""Subprocess launcher exercise using a fake wpsjs binary and real HTTP renderer."""
import base64
import io
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request,urlopen

from PIL import Image,ImageSequence
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import bridge
from studio import encode


class PairBridge(unittest.TestCase):
    def setUp(self):
        self.state=bridge.RenderState(launch=False)
        self.addCleanup(self.state.close)
        self.data=dict(mode="pair",background=encode(Image.new('RGB',(270,130),'#1969cd')),
                       rect=[30,24,92,60],second=[142,32,100,52],preset="jade",options={"period":1.5})

    def test_two_rects_are_joined(self):
        reply=bridge.render_request(self.data,self.state)
        self.assertEqual(reply['suffix'],'.gif')
        with Image.open(io.BytesIO(base64.b64decode(reply['asset']))) as im:
            self.assertEqual(im.size,(212,60))
            elapsed=0
            alphas=[]
            for f in ImageSequence.Iterator(im):
                elapsed+=f.info["duration"]
                alphas.append(f.convert('RGBA').getpixel((101,32))[3])
            self.assertEqual(elapsed,1500)
            self.assertEqual(alphas[0],0)
            self.assertEqual(max(alphas),255)

    def test_bad_pair_request(self):
        for changes in [dict(preset='blue'),dict(mask=self.data['background']),
                        dict(second=[40,25,80,30]),dict(second=None),dict(second=[10,2,3,False])]:
            with self.subTest(changes=tuple(changes)),self.assertRaises(ValueError):
                bridge.render_request(dict(self.data,**changes),self.state)


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.project=self.folder/'演示 插件'
        self.project.mkdir()
        (self.project/'package.json').write_text('{}')
        self.config=self.project/'liquidglass-local.js'
        self.profile=self.folder/'.liuli'/'wps-launch.json'
        self.env={**os.environ,'HOME':str(self.folder),'PATH':str(self.folder)+os.pathsep+os.environ["PATH"]}
        self.command=[sys.executable,str(ROOT/'src'/'bridge.py'),'--port','0']
        self.tool=self.folder/'wpsjs'

    def test_non_project_and_missing_cli(self):
        with self.assertRaises(ValueError):bridge.wps_settings(self.folder)
        with patch.object(bridge.shutil,"which",return_value=None):
            with self.assertRaises(ValueError):bridge.wps_settings(self.project)

    def test_existing_file_and_busy_port(self):
        self.config.write_text("leave alone")
        with self.assertRaises(FileExistsError):bridge.serve(0,self.config)
        self.assertEqual(self.config.read_text(),"leave alone")
        self.config.unlink()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));sock.listen(1)
            with self.assertRaises(OSError):bridge.serve(sock.getsockname()[1],self.config)
            self.assertFalse(self.config.exists())

    @unittest.skipUnless(os.name=='posix','shell shim for a Linux WPS session')
    def test_wps_cli_failure_keeps_no_file(self):
        self.tool.write_text("#!/bin/sh\nexit 9\n");self.tool.chmod(0o755)
        result=subprocess.run(self.command+["--wps",str(self.project)],capture_output=True,env=self.env,timeout=15)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.profile.exists())

    @unittest.skipUnless(os.name=='posix','shell shim for a Linux WPS session')
    def test_first_start_restart_and_shutdown(self):
        self.tool.write_text('#!/bin/sh\ntest "$1" = debug && test -s liquidglass-local.js && echo started >> calls\n')
        self.tool.chmod(0o755)
        for index in range(2):
            cmd=self.command+["--wps"]+([str(self.project)] if not index else [])
            with subprocess.Popen(cmd,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
                try:
                    for _ in range(140):
                        calls=self.project/'calls'
                        if (calls.exists() and len(calls.read_text().splitlines())==index+1
                                and self.profile.is_file()):break
                        if proc.poll() is not None:self.fail(proc.stderr.read().decode())
                        time.sleep(.08)
                    else:self.fail("WPS launcher failed to start")
                    js=self.config.read_text()
                    cfg=json.loads(js.split(' = ',1)[1].strip().rstrip(';'))
                    self.assertNotIn(cfg['token'],self.profile.read_text())
                    data=dict(mode='static',background=encode(Image.new('RGB',(90,57),'#2a7bdc')),
                              rect=[18,14,48,30],preset='crystal',rotation=19)
                    req=Request(cfg['url'],json.dumps(data).encode(),headers={
                        "Content-Type":"application/json","Origin":"http://127.0.0.1:3100",
                        "X-Glass-Token":cfg['token']})
                    with urlopen(req,timeout=10) as response:
                        self.assertEqual(json.load(response)['rotation'],19)
                    if index:self.config.write_text("replacement")
                    proc.send_signal(signal.SIGINT)
                    self.assertEqual(proc.wait(timeout=8),0)
                    if index:self.assertEqual(self.config.read_text(),"replacement")
                    else:self.assertFalse(self.config.exists())
                finally:
                    if proc.poll() is None:proc.kill()


if __name__=="__main__":unittest.main()
