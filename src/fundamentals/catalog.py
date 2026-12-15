"""Stable capability IDs for Stage 04; source-dependent tasks remain explicit."""
_TASKS = [
("P04-01","PDF financial statement extraction",True,"awaiting_source"),
("P04-02","XLSX financial statement extraction",False,"implemented"),
("P04-03","Legacy XLS extraction adapter",True,"awaiting_dependency"),
("P04-04","Canonical account taxonomy mapping",False,"implemented"),
("P04-05","Unmapped account preservation and review queue",False,"implemented"),
("P04-06","Financial period and frequency validation",False,"implemented"),
("P04-07","Currency and unit validation",False,"implemented"),
("P04-08","Reported/restated/adjusted statement distinction",False,"implemented"),
("P04-09","Publication and receipt timestamp controls",False,"implemented"),
("P04-10","Source-document and source-row lineage",True,"awaiting_source"),
("P04-11","Gross and operating margin analysis",False,"implemented"),
("P04-12","Liquidity and working-capital analysis",False,"implemented"),
("P04-13","Leverage and debt-coverage analysis",False,"implemented"),
("P04-14","Cash-flow and free-cash-flow analysis",False,"implemented"),
("P04-15","EPS and DPS calculation",False,"implemented"),
("P04-16","Earnings-quality diagnostics",False,"implemented"),
("P04-17","Historical financial trend analysis",False,"implemented"),
("P04-18","Peer comparability controls",True,"awaiting_source"),
("P04-19","Ownership structure and concentration inputs",True,"awaiting_source"),
("P04-20","Management and governance evidence",True,"awaiting_source"),
("P04-21","Competitive advantage and business model evidence",True,"awaiting_source"),
("P04-22","Industry and market-share evidence",True,"awaiting_source"),
]
def fundamental_stage04_catalog():
    return [{"id":i,"capability":n,"source_dependent":s,"source_status":st,
             "implementation_status":"implemented" if st=="implemented" else st}
            for i,n,s,st in _TASKS]
