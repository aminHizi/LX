import os, re
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ["GEMINI_MODEL"]

PROMPT = (
    "Convert the content of this image to LaTeX. "
    "Reproduce everything exactly as it appears, in the same order, without solving, summarizing, or correcting anything. "
    "Use math mode for equations (inline $...$, display \\[...\\], and aligned for multi-line equations). "
    "Use tabular for tables, itemize or enumerate for lists, and \\section for headings. "
    "If a part is unclear, give your best guess followed by % unclear. "
    "If the image contains a figure or diagram that can't be transcribed, write a comment like % figure: short description. "
    "Output a complete, compilable document: start with \\documentclass{article}, include \\usepackage{amsmath, amssymb, amsfonts, graphicx}, "
    "then \\begin{document} ... \\end{document}. "
    "Return only the LaTeX code, with no explanations and no code fences."
)

def strip_fences(text: str) -> str:
    text = text.strip()
    m = re.match(r"^```(?:latex|tex)?\s*\n(.*?)\n```$", text, re.S)
    return (m.group(1) if m else text).strip()

def extract_body(latex: str) -> str:
    m = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", latex, re.S)
    if m:
        return m.group(1).strip()
    latex = re.sub(r"\\documentclass(\[.*?\])?\{.*?\}", "", latex)
    latex = re.sub(r"\\usepackage(\[.*?\])?\{.*?\}", "", latex)
    return latex.strip()

async def generate(state):
    resp = await client.aio.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=state["image"], mime_type=state["mime"]), PROMPT],
        config=types.GenerateContentConfig(temperature=0),
    )
    return {"latex": extract_body(strip_fences(resp.text))}