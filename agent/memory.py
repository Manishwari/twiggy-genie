from dataclasses import dataclass,field

@dataclass
class Conversation:
    history:list[dict]=field(default_factory=list)
    pending:dict|None=None
    extra_stage:bool=False
    constraints:dict=field(default_factory=dict)
    suggested:dict|None=None
    last_order_id:str|None=None

    def remember(self,prompt,response):
        self.history += [{"role":"user","content":prompt},{"role":"assistant","content":response}]
        self.history=self.history[-20:]
