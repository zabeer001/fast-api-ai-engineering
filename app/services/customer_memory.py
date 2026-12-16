import re

def merge(known, sources, updates, text, message_id):
    facts=dict(known); versions=dict(sources)
    for field, update in updates.items():
        if field not in {'name','business','location','automation_need','phone'} or not isinstance(update,dict): continue
        value,evidence=update.get('value'),update.get('evidence')
        if not isinstance(value,str) or not isinstance(evidence,str) or not value.strip() or not evidence.strip(): continue
        normalize=lambda x: ' '.join(x.casefold().split())
        if normalize(evidence) not in normalize(text) or normalize(value) not in normalize(evidence): continue
        if len(value)>500 or versions.get(field,0)>=message_id: continue
        facts[field]=value.strip();versions[field]=message_id
    return facts,versions
