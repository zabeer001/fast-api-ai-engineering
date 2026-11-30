import urllib.request, tarfile, shutil, json
from pathlib import Path
base=Path('/var/www/voice-service/samples')
url='https://huggingface.co/datasets/google/fleurs/resolve/main/data/bn_in/audio/test.tar.gz'
with urllib.request.urlopen(url, timeout=90) as source:
    with tarfile.open(fileobj=source,mode='r|gz') as archive:
        for member in archive:
            if member.isfile() and member.name.endswith('.wav'):
                with archive.extractfile(member) as audio, (base/'bangla-human.wav').open('wb') as target:
                    shutil.copyfileobj(audio,target)
                filename=Path(member.name).name
                print('Downloaded',filename,member.size,flush=True)
                break
with urllib.request.urlopen('https://huggingface.co/datasets/google/fleurs/resolve/main/data/bn_in/test.tsv',timeout=30) as source:
    lines=source.read().decode().splitlines()
row=next(line for line in lines if filename in line)
metadata={'source':url,'filename':filename,'reference_row':row,'license':'CC-BY-4.0, Google FLEURS'}
(base/'bangla-human-source.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
print(row,flush=True)
