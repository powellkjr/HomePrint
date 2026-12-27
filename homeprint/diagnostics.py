from .recipients import esc,name

def view(documents,config):
    out='<section class="panel"><h3>Rule diagnostics</h3><p>Calendar test events only. An empty feed is treated as empty for this simulation, not as a verified calendar connection.</p>'
    for m in documents:
        statuses=m.get('diagnostics',[])
        count=sum(r['status']=='matched' for r in statuses)
        out+=f'<details><summary>{esc(m["title"])} · {esc(name(config,m["recipient"]))} · {esc(m["date"])} ({count}/{len(statuses)} matched)</summary><div class="diagnostics-list">'
        for r in statuses:
            reasons='; '.join(x['reason'] for x in r['messages'])
            out+=f'<div class="diagnostic-row"><strong>{esc(r["name"])}</strong><span class="diagnostic-{esc(r["status"])}">{esc(r["status"].title())}</span><small>{esc(reasons)}</small></div>'
        for o in m.get('overrides',[]):
            out+='<p>Active override: '+esc(o.get('text') or o.get('reason') or 'Skip rule(s)')+'</p>'
        out+='<h4>Output sources</h4>'
        for x in m.get('items',[]):
            sources=[next((r.get('name',r['id']) for r in config['rules'] if r['id']==i),'Temporary override' if i.startswith('override:') else i) for i in x.get('sources',[])]
            out+='<p>'+esc(x['text'])+' <small>← '+esc(', '.join(sources))+'</small></p>'
        out+='</div></details>'
    return out+'</section>'
