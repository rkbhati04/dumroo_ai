"""Score eligible candidates without writing to reputation."""
from .agents.tools import OPTIONS


def rank_for_task(network, candidates, blocked, lead, skill, graph):
    required = [key for key in graph if key in OPTIONS and OPTIONS[key][0] == skill]
    ranked = []
    for agent in candidates:
        missing = [OPTIONS[key][1] for key in required if key not in agent['extras']]
        if missing:
            blocked.append(agent['name'] + ' needs ' + ', '.join(missing))
            continue
        # Distinct verified ledgers cap the benefit of working repeatedly with this lead.
        history = network.one("""SELECT COUNT(DISTINCT t.work_key) AS shared
            FROM jobs j JOIN trust_inputs t ON t.run=j.run JOIN runs r ON r.id=j.run
            WHERE j.agent=? AND j.lead=? AND j.skill=? AND j.state='pass'
              AND r.state='completed' AND r.scenario='sales'""", agent['id'], lead, skill)
        # Exact skills and mandatory tools are eligibility gates. For a general
        # reconciliation, prefer a provider that can also explain a refund gap.
        tool_points = 15
        if skill == 'reconcile' and 'refunds' not in agent['extras'] and 'compare_reports' not in graph:
            tool_points = 10
        factors = dict(skill=30, trust=agent['score'] * .25,
                       experience=15 * min(agent['successes'], 10) / 10,
                       tools=tool_points, availability=10 / (1 + agent['busy']),
                       collaboration=min(history['shared'], 5))
        ranked.append(dict(agent, selection=sum(factors.values()), factors=factors))
    ranked.sort(key=lambda a: (-a['selection'], a['busy'], a['id']))
    return ranked
