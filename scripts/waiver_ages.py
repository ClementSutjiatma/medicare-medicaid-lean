"""Encode single age conditions where a CMS waiver summary has one unambiguous band.
The function concerns only the described group. Other eligibility terms stay in the source."""
import csv, json, re
from pathlib import Path
from lxml import html

ROOT=Path(__file__).resolve().parents[1]
def tidy(text):
    return ' '.join(text.split())
def generate():
    versions={}
    for p in sorted((ROOT/'evidence/waivers').glob('*.html')):
        document=html.parse(str(p))
        heading=document.xpath('//main//h1')
        if not heading:continue
        title=tidy(heading[0].text_content())
        body=tidy(document.xpath('//main')[0].text_content())
        if not re.search(r'Status:\s*Approved\b',body):continue
        versions[title]=p.stem
    found=[]
    for p in sorted((ROOT/'evidence/state-waiver-descriptions').glob('*.html')):
        for row in html.parse(str(p)).xpath('//main//div[@class="views-row"]'):
            headers=row.xpath('.//h4/a')
            if len(headers)!=1:continue
            title=tidy(headers[0].text_content())
            if title not in versions:continue
            text=tidy(' '.join(row.xpath('.//div[contains(@class,"views-field-field-waiver-page-text")]//text()')))
            ranges=list(re.finditer(r'\bages?\s+(\d+)\s*(?:[-–]\s*(\d+)\s*years?\b|(?:years?\s+)?(?:and|or)\s+older\b)',text,re.I))
            if len(ranges)!=1 or len(re.findall(r'\bages?\b',text,re.I))!=1:continue
            m=ranges[0]
            # Only extract an explicit age qualifier for the group immediately
            # preceding it, followed by the stated level-of-care condition.
            if not re.match(r'\s*,?\s*who meet',text[m.end():],re.I):continue
            if ' to individuals' not in text[:m.start()].lower():continue
            lo=int(m[1]);hi=int(m[2]) if m[2] else None
            if hi is not None and hi<lo:raise ValueError(title)
            found.append((versions[title],p.stem,title,lo,hi,m[0],text))
    if len({x[0] for x in found})!=len(found):raise ValueError("duplicate waiver version")
    with (ROOT/'docs/waiver-age-sources.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(('cms_node','state','waiver_version','min_age','max_age_inclusive','age_phrase','full_summary'));w.writerows(found)
    code=['-- Generated from exact CMS waiver-version matches by scripts/waiver_ages.py.',
          'import Std','namespace Rules.Waivers','structure AgeBand where','  lower : Nat',
          '  upper : Option Nat','  deriving Repr, DecidableEq','',
          '/-- Age condition of the stated subgroup only, by CMS directory node. -/',
          'def publishedAgeBand : Nat → Option AgeBand']
    for id,state,title,lo,hi,_,_ in found:
        code.extend(['  -- '+state+'  '+title.replace('\n',' '),f'  | {id} => some ⟨{lo}, '+('none' if hi is None else f'some {hi}')+'⟩'])
    code+=['  | _ => none','',
           'def ageCondition (node ageYears : Nat) : Option Bool := do',
           '  let band ← publishedAgeBand node',
           '  return band.lower ≤ ageYears && band.upper.all (ageYears ≤ ·)','',
           'theorem unknown_waiver (n age : Nat) (h : publishedAgeBand n = none) :',
           '    ageCondition n age = none := by simp [ageCondition, h]','end Rules.Waivers']
    (ROOT/'Rules/Waivers.lean').write_text('\n'.join(code)+'\n')
    print('Waiver age predicates',len(found),'jurisdictions',len({x[1] for x in found}))
if __name__=='__main__':generate()
