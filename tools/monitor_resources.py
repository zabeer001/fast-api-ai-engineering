import json
from pathlib import Path
import subprocess
import time

stop = Path('/tmp/voice-answer-monitor.stop')
deadline = time.monotonic() + 900
while time.monotonic() < deadline and not stop.exists():
    result = subprocess.check_output(['docker', 'stats', '--no-stream', '--format', '{{json .}}']).decode()
    record = {'time': time.time(), 'containers': [json.loads(line) for line in result.splitlines()]}
    print(json.dumps(record), flush=True)
    time.sleep(8)
