"""Capture a selected PipeWire microphone over SSH into a local, valid WAV.

No audio-server listener, default-device change, or remote temporary recording.
The remote capture has an independent deadline if the transport disappears.
"""
import argparse
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import wave

def capture_command(host,target,seconds):
    if not host or host.startswith('-') or any(c.isspace() for c in host):raise ValueError('Expected an SSH host alias')
    if not target or target.startswith('-'):raise ValueError('Expected a PipeWire source name')
    remote=['timeout','--signal=INT',str(seconds+5),'pw-record','--raw','--rate=16000','--channels=1','--format=s16','--target='+target,'-']
    return ['ssh','-T','-o','BatchMode=yes','-o','ServerAliveInterval=5','-o','ServerAliveCountMax=2',host,shlex.join(remote)]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',required=True);parser.add_argument('--target',required=True)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--max-seconds',type=int,default=300)
    args=parser.parse_args();seconds=max(1,min(args.max_seconds,300))
    process=subprocess.Popen(capture_command(args.host,args.target,seconds),stdout=subprocess.PIPE,stderr=sys.stderr)
    stopping=False
    def stop(signum,frame):
        nonlocal stopping
        stopping=True
        if process.poll() is None:process.terminate()
    signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
    written=0
    try:
        with wave.open(str(args.output),'wb') as recording:
            recording.setnchannels(1);recording.setsampwidth(2);recording.setframerate(16000)
            recording.writeframes(b'')
            pending=b''
            while not stopping and written<seconds*32000:
                chunk=os.read(process.stdout.fileno(),3200)
                if not chunk:break
                pending+=chunk;count=min(len(pending)//2*2,seconds*32000-written)
                if count:
                    recording.writeframes(pending[:count]);written+=count;pending=pending[count:]
                    # Keep the header and body readable by the existing VAD monitor.
                    recording._file.flush()
        if not stopping and written<3200:
            raise RuntimeError('Remote microphone returned no usable audio')
        code=process.poll()
        if not stopping and code not in (None,0,124):raise RuntimeError('Remote microphone transport stopped')
    finally:
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=3)
        except subprocess.TimeoutExpired:process.kill();process.wait()
        if process.stdout:process.stdout.close()
    return 0

if __name__=='__main__':raise SystemExit(main())
