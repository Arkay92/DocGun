from __future__ import annotations
from collections import defaultdict
from statistics import median
from docgun.domain.models import DocumentElement, IngestedDocument

def infer_layout(document: IngestedDocument) -> IngestedDocument:
    pages: dict[int, list[DocumentElement]] = defaultdict(list); unpaged = []
    for element in document.elements:
        (pages[element.location.page] if element.location and element.location.page else unpaged).append(element)
    ordered = []; hierarchy: list[str] = []
    for page in sorted(pages):
        items = pages[page]; page_width = max((e.location.x1 or 0 for e in items if e.location), default=0)
        widths = [e.location.x1-e.location.x0 for e in items if e.location and None not in (e.location.x0,e.location.x1)]
        narrow = bool(widths and page_width and median(widths) < page_width*.65)
        items.sort(key=lambda e: ((e.location.x0 or 0)//(page_width/2 or 1), e.location.y0 or 0) if narrow else (e.location.y0 or 0,e.location.x0 or 0))
        for order, element in enumerate(items,1):
            text=(element.text or "").strip()
            if element.type=="paragraph" and text and len(text)<100 and (text.isupper() or text.istitle()):
                element.type="heading"; element.metadata["layout_inferred_type"]=True
            if element.type in {"title","heading"} and text: hierarchy=[text]
            elif not element.hierarchy: element.hierarchy=hierarchy.copy()
            element.metadata.update({"reading_order":order,"layout_page":page}); ordered.append(element)
    document.elements=ordered+unpaged; document.metadata["layout_intelligence"]="column-aware-v1"
    return document
