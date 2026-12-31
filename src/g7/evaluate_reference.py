"""Contador de incidencias SimHVAC del .err. Extracto literal de un modulo anterior del Grupo 7: solo lo que usa el codigo publicado."""
import re

from mixed import require


def warnings(output):
    content=(output/'eplusout.err').read_text(encoding='utf8')
    lines=content.splitlines()
    simple=[]
    extra=[]
    for i,line in enumerate(lines):
        if '** Warning ** SimHVAC: Maximum iterations' in line and 'RUN PERIOD 1' in line:
            comments=[]
            for continuation in lines[i+1:]:
                if '**   ~~~   **' not in continuation:
                    break
                comments.append(continuation)
            simple.append(dict(line=i+1,warning=line,continuation=comments))
        elif re.search(r'SimHVAC: Exceeding Maximum iterations .*continues',line):
            for tail in lines[i+1:i+7]:
                match=re.search(r'This error occurred\s+(\d+)\s+total times',tail)
                if match:
                    extra.append(dict(line=i+1,warning=line,count=int(match[1])))
                    break
    end=(output/'eplusout.end').read_text(encoding='utf8')
    totals=re.search(r'Completed Successfully--\s*(\d+) Warning;\s*(\d+) Severe',end)
    require(totals and int(totals[2])==0,'engine finish')
    classified='NUMERICALLY_INCONCLUSIVE' if simple or extra else 'ACCEPTABLE_WITH_LIMITATIONS'
    return dict(engine_warnings=int(totals[1]),severe=0,individual=simple,recurring=extra,
                counted_incidents=len(simple)+sum(r['count'] for r in extra),
                status=classified,scope='performance contrasts still require numerical scope assessment')
