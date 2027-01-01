"""Small HTML reader-mode and find-in-page utilities."""
from __future__ import annotations
from dataclasses import dataclass
from html.parser import HTMLParser
from html import unescape

@dataclass(frozen=True)
class Link:
    text: str
    href: str

class _ReaderParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg"}
    def __init__(self): super().__init__(convert_charrefs=True); self.parts=[]; self.links=[]; self.skip=0; self.link_href=None; self.link_parts=[]
    def handle_starttag(self, tag, attrs):
        tag=tag.lower(); attrs=dict(attrs)
        if tag in self.SKIP: self.skip += 1; return
        if self.skip: return
        if tag == "a" and attrs.get("href"):
            self.link_href=attrs["href"]; self.link_parts=[]
        if tag in {"p","div","article","section","h1","h2","h3","h4","li","br","blockquote","pre"}: self.parts.append("\n")
    def handle_endtag(self, tag):
        tag=tag.lower()
        if tag in self.SKIP and self.skip: self.skip -= 1; return
        if self.skip: return
        if tag == "a" and self.link_href is not None:
            text="".join(self.link_parts).strip(); self.links.append(Link(text,self.link_href)); self.link_href=None
        if tag in {"p","div","article","section","h1","h2","h3","h4","li","blockquote","pre"}: self.parts.append("\n")
    def handle_data(self, data):
        if self.skip: return
        clean=" ".join(data.split())
        if clean:
            self.parts.append(clean); self.parts.append(" ")
            if self.link_href is not None: self.link_parts.append(clean)

def readable_text(html: str) -> str:
    parser=_ReaderParser(); parser.feed(html); parser.close(); return " ".join("".join(parser.parts).split())

def extract_links(html: str) -> list[Link]:
    parser=_ReaderParser(); parser.feed(html); parser.close(); return parser.links

@dataclass(frozen=True)
class FindMatch:
    start: int
    end: int
    text: str

def find_in_page(text: str, needle: str, *, case_sensitive: bool = False) -> list[FindMatch]:
    if not needle: return []
    if case_sensitive:
        haystack = text; target = needle; positions = list(range(len(text)))
    else:
        pieces = []; positions = []
        for original_index, character in enumerate(text):
            folded = character.casefold(); pieces.append(folded); positions.extend([original_index] * len(folded))
        haystack = "".join(pieces); target = needle.casefold()
    result=[]; start=0
    while True:
        index=haystack.find(target,start)
        if index < 0: return result
        if target:
            original_start = positions[index]
            original_end = positions[index + len(target) - 1] + 1
        else:
            original_start = original_end = index
        result.append(FindMatch(original_start,original_end,text[original_start:original_end])); start=index+max(1,len(target))
