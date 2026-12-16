import json,re
from app.core.config import ROOT


FIELDS = {'name','business','location','automation_need','phone','language'}

CONTACTS_BN = 'মারিয়া ম্যাডাম: +880 1837 256 308। টেকনিক্যাল আলোচনা: 01926645737। সময়: সকাল ৯টা–রাত ১২টা, বাংলাদেশ সময়।'

CONTACTS_EN = 'Maria Madam: +880 1837 256 308. Technical: 01926645737. Hours: 9 AM–12 midnight, Bangladesh time.'

def capture(text, known, phone=None):
    facts = dict(known)
    patterns = {
      'name': r'(?:^|[.!।]\s*)(?:my name is|amar nam|amr nam|আমার নাম)\s+([^.!?।\n]{1,100})',
      'business': r'\b(?:my|our|amar|amr|amader)\s+([^.!?।\n]{1,100}?)\s+(?:er\s+)?business\b',
      'location': r'\b(?:i (?:now )?live in|i am based in|ami)\s+([^.!?।\n]{1,80}?)(?:\s+[te]+ thaki|[.!।]|$)',
      'automation_need': r'(?:^|[.!।]\s*)([^.!?।\n]{1,300}\s+(?:automation chai|automate korte chai))',
    }
    # Explicit requested industry software is a business/topic fact, not a model guess.
    match = re.search(r'\b(?:need|want|looking for)\s+(?:a\s+|an\s+)?([a-z][a-z -]{2,60}?)\s+(?:software|erp|system)\b',text,re.I)
    if match and match[1].strip().lower() not in {'erp','custom','management','business'}:
        facts['business']=match[1].strip()
    match = re.search(r'\b(?:i run|i own|my business is|our business is)\s+([^.!?।\n]{1,100})',text,re.I)
    if match: facts['business']=match[1].strip()
    match = re.fullmatch(r'\s*((?:[a-z]+[ -]){0,3}[a-z]+\s+(?:factory|house|shop|restaurant|pharmacy))\s*[.!।]?\s*', text, re.I)
    if match and not re.search(r'\b(?:what|which|your|their|not|no|about|example)\b',text,re.I):
        facts['business']=match[1].strip()
    for field, pattern in patterns.items():
        match = re.search(pattern,text,re.I)
        if match: facts[field] = match[1].strip()
    for field in FIELDS - {'language'}:
        match = re.search(r'(?:^|\n)'+field+r'\s*[:=]\s*([^\n]{1,500})',text,re.I)
        if match: facts[field] = match[1].strip()
    if phone and re.fullmatch(r'\+?[0-9 ()-]{8,40}',phone): facts.setdefault('phone',phone)
    if re.fullmatch(r'\+?[0-9 ()-]{8,40}',text.strip()): facts['phone']=text.strip()
    if re.search(r'[\u0980-\u09ff]|\b(amr|amar|ami|lagbe|dorkar|kori|chai|koto|eita|sathe|sathey|apnar|apnara|apnader|den|koren|banan|parben|ache)\b',text,re.I) or re.fullmatch(r'(hi|hello|hey)[!.\s]*',text,re.I):
        facts['language']='bn'
    elif not re.fullmatch(r'(ok|okay|yes|no|thanks|sure)[!.\s]*',text,re.I): facts.setdefault('language','en')
    return facts

def capability_answer(text, facts):
    availability=re.search(r'\b(?:do you|can you|does your team)\b.{0,70}\b(?:provide|offer|develop|build|make|have)\b|\bapnara\b.{0,70}\b(?:den|koren|banan|korben)\b|আপনারা.{0,70}(?:দেন|করেন|তৈরি|বানান)',text,re.I)
    if not availability or not re.search(r'\b(?:software|automation|erp|website|app|saas)\b|সফটওয়্যার|অটোমেশন|ওয়েবসাইট|ইআরপি',text,re.I):return None
    bn=facts.get('language')=='bn'
    sectors=[
      (r'buying[ -]*house|বায়িং হাউস|বাইং হাউস','buying houses','বায়িং হাউসের'),
      (r'\bagro\b|agriculture|agricultural|কৃষি','agro businesses','কৃষি ব্যবসার'),
      (r'jute[ -]*factor|পাটকল|পাটের কারখানা','jute factories','পাটের কারখানার'),
      (r'pharmacy|ফার্মেসি','pharmacies','ফার্মেসির'),
      (r'garments|গার্মেন্টস','garment businesses','গার্মেন্টস ব্যবসার'),
    ]
    for pattern,english,bangla in sectors:
        if re.search(pattern,text,re.I):
            return ('জি স্যার, আমরা '+bangla+' জন্য কাস্টম সফটওয়্যার এবং কাজের ধাপগুলো অটোমেট করার ব্যবস্থা তৈরি করি।') if bn else ('Yes Sir, we provide custom software for '+english+', including workflow automation.')
    if re.search(r'\berp\b|ইআরপি',text,re.I):
        return 'জি স্যার, আমরা ব্যবসার প্রয়োজন অনুযায়ী ERP সফটওয়্যার এবং ওয়ার্কফ্লো অটোমেশন তৈরি করি।' if bn else 'Yes Sir, we develop ERP software and workflow automation tailored to business needs.'
    return 'জি স্যার, আমরা ব্যবসার প্রয়োজন অনুযায়ী কাস্টম সফটওয়্যার ও অটোমেশন তৈরি করি।' if bn else 'Yes Sir, we develop custom software and workflow automation tailored to business needs.'

def approved(text, facts, kind='text'):
    bn = facts.get('language','bn') == 'bn'
    if kind == 'optout': return ('স্যার, ঠিক আছে। আর মেসেজ পাঠাবো না।' if bn else 'Sir, understood. We will not send further messages.',None)
    if kind in {'image','document'}: return ('স্যার, ফাইলটি টিমের কাছে রেখেছি। এক লাইনে এটি কী নিয়ে জানাবেন?' if bn else 'Sir, your attachment is with our team. Could you explain it in one line?','media')
    if re.fullmatch(r'(hi|hello|hey|salam|হ্যালো)[!.\s]*',text,re.I):
        return ('স্যার, কীভাবে সাহায্য করতে পারি?' if bn else 'Sir, how can I help?',None)
    if re.fullmatch(r'(thanks|thank you|ধন্যবাদ)[!.\s]*',text,re.I):
        return ('স্যার, ধন্যবাদ। দরকার হলে এই চ্যাটেই লিখবেন।' if bn else 'Sir, thank you. Message us here whenever you need help.',None)
    if re.search(r'\b(price|pricing|cost|koto|dam|quote|quotation)\b|দাম|খরচ|কত',text,re.I):
        return (('স্যার, খরচ কাজের জটিলতার ওপর নির্ভর করে। আপনার ব্যবসার কাজগুলো দেখে কোথায় খরচ কমানো সম্ভব তা বুঝে টিম কোটেশন দেবে ও যোগাযোগ করবে। '+CONTACTS_BN) if bn else ('Sir, pricing depends on complexity. Our team will review your business workflow and opportunities to reduce operating costs, then contact you with a quotation. '+CONTACTS_EN),'pricing_audit')
    if re.fullmatch(r'(contacts?|phone number|যোগাযোগ)[?!.\s]*',text,re.I): return (('স্যার, '+CONTACTS_BN) if bn else ('Sir, '+CONTACTS_EN),None)
    if re.search(r'\b(call me|human|callback|support|not working|proposal|renewal)\b|কাজ করছে না|কল করুন',text,re.I):
        return ('স্যার, আপনার অনুরোধ টিমের কাছে রেখেছি। মারিয়া ম্যাডাম বিস্তারিত আলোচনা করবেন।' if bn else 'Sir, your request is with our team. Maria Madam will discuss the details.','support')
    capability = capability_answer(text, facts)
    if capability: return capability,None
    if re.search(r'\b(erp|automation|automate|software|website|saas|wbesite)\b|অটোমেশন|সফটওয়্যার|ইআরপি|ওয়েবসাইট',text,re.I):
        business=facts.get('business','')
        if not business:
            return ('স্যার, উপযুক্ত সফটওয়্যার বা অটোমেশন তৈরি করা যেতে পারে। আপনার ব্যবসা কী নিয়ে?' if bn else 'Sir, we can develop suitable software or automation. What does your business do?',None)
        if re.search(r'buying house|বায়িং হাউস|বাইং হাউস',business,re.I):
            suggestion='আপনার বায়িং হাউসে বায়ারের অর্ডার, গার্মেন্টসের কাজের আপডেট ও হিসাব এক জায়গায় আনার সফটওয়্যার তৈরি করা যেতে পারে।'
            english='We can develop software to bring buyer orders, factory updates and accounts together for your buying house.'
        elif re.search(r'pharmacy|ফার্মেসি',business,re.I):
            suggestion='আপনার ফার্মেসির ভেন্ডরের অর্ডার ও সংশ্লিষ্ট কাজের আপডেট এক জায়গায় আনার অটোমেশন তৈরি করা যেতে পারে।'
            english='We can develop automation to organize pharmacy vendor orders and related workflow updates.'
        else:
            suggestion='আপনার ব্যবসার কাজ সহজ করতে উপযুক্ত সফটওয়্যার বা অটোমেশন তৈরি করা যেতে পারে।'
            english='We can develop software or automation suited to your business workflow.'
        return (('স্যার, '+suggestion+' আপনার বিস্তারিত বিজনেস ডেভেলপমেন্ট টিমের কাছে পাঠিয়েছি। মারিয়া ম্যাডাম আপনার সাথে যোগাযোগ করবেন।') if bn else ('Sir, '+english+' Your details are with business development. Maria Madam will contact you.'),'business_development')
    from pathlib import Path
    for item in json.loads((ROOT/'approved_knowledge.json').read_text()):
        triggers=[part.strip() for part in item.get('triggers','').split(',')]
        if any(trigger and re.search(r'(?<!\w)'+re.escape(trigger)+r'(?!\w)',text,re.I) for trigger in triggers):
            content=item['bn' if bn else 'en']
            return (('স্যার, ' if bn else 'Sir, ')+content,None)
    return None,None
