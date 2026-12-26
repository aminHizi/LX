from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    iteration: int
    latexText: str
    latexAccepted: bool
    maxIterations: int

def generateLatex(state:State):
    #this is a request to the llm via api that will return latexText
    return ({'latexText': state['latexText'], 'iteration': state['iteration'] + 1})
def checkLatex(state:State):
    #if the output satisfy our conditions 
    return ({'latexAccepted': state['latexAccepted']})
def route(state:State):
    if state['latexAccepted']:
        return END
    else:
        return 'generateLatex'
g = StateGraph(State)
g.add_node('generateLatex', generateLatex)
g.add_node('checkLatex', checkLatex)
g.add_edge(START, 'generateLatex')
g.add_edge('generateLatex', 'checkLatex')
g.add_edge('checkLatex', route)
app = g.compile()
result = app.invoke({'iteration': 0, 'latexText': '', 'latexAccepted': False, 'maxIterations': 5})