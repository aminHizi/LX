from langraph.graph import START,END
from typing import TypedDict

class State(TypedDict):
    iteration: int
    latexText: str
    latexAccepted: bool
    maxIterations: int

def generateLatex(state:State):