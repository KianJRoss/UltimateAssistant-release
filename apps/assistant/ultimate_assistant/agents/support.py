"""Advisory helper matching; the calling director retains dispatch authority."""
from .. import decision_interface as di


def recommend(task, agents, models, candidates, *, backend=None):
    inventory={m['id']:m for m in models if m.get('id')}
    eligible={};unavailable=[]
    for name in dict.fromkeys(candidates):
        agent=agents.get(name)
        if agent is None:
            unavailable.append({'agent':name,'reason':'unknown_agent'});continue
        model=inventory.get(agent.model)
        if model is None or model.get('circuit_open') or model.get('quota_exhausted'):
            unavailable.append({'agent':name,'reason':'model_unavailable'});continue
        eligible[name]=agent
    if not eligible:
        return {'recommendation':None,'advisory':True,'eligible':[],'unavailable':unavailable,'decision_route':'rules'}
    questions={name:('The assigned subtask is a good match for this supporting helper role: '+a.description+
                     ' Judge the requested work, not words quoted as examples. The helper supplies work or evidence; '
                     'the calling director retains final task authority.') for name,a in eligible.items()}
    module=di.Module('route',questions,{name:name for name in eligible},none='__director__')
    result=di.run(module.point(),{'task':task[:12000]},rule=lambda:'__director__',backend=backend)
    selected=result.value if result.value in eligible else None
    return {'recommendation':selected,'advisory':True,'decision_route':result.route,
            'fallback_reason':result.fallback_reason or None,
            'eligible':[{'agent':a.name,'model':a.model} for a in eligible.values()],
            'unavailable':unavailable}
