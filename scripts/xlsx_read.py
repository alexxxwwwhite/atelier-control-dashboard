"""Read cached XLSX values with the Python standard library; never execute formulas."""
import io, posixpath, re, zipfile
import xml.etree.ElementTree as ET

NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'

class Workbook:
    def __init__(self, data):
        self.z = zipfile.ZipFile(io.BytesIO(data))
        self.strings = []
        if 'xl/sharedStrings.xml' in self.z.namelist():
            for _, el in ET.iterparse(self.z.open('xl/sharedStrings.xml'), events=('end',)):
                if el.tag == '{'+NS['s']+'}si':
                    self.strings.append(''.join(el.itertext()))
                    el.clear()
        rels = ET.fromstring(self.z.read('xl/_rels/workbook.xml.rels'))
        paths = {x.get('Id'): posixpath.normpath('xl/'+x.get('Target')) if not x.get('Target').startswith('/') else x.get('Target').lstrip('/') for x in rels}
        root = ET.fromstring(self.z.read('xl/workbook.xml'))
        self.sheets = {s.get('name'):paths[s.get(RID)] for s in root.find('s:sheets',NS)}

    def rows(self, sheet, bounds):
        start_col,start_row,end_col,end_row = bounds
        result = [[] for _ in range(end_row-start_row+1)]
        with self.z.open(self.sheets[sheet]) as f:
            for _, row in ET.iterparse(f, events=('end',)):
                if row.tag != '{'+NS['s']+'}row': continue
                rn = int(row.get('r'))
                if rn > end_row: break
                if rn >= start_row:
                    cells = []
                    for c in row.findall('s:c',NS):
                        letters = re.match('[A-Z]+',c.get('r')).group()
                        cn=0
                        for ch in letters: cn=cn*26+ord(ch)-64
                        if not start_col<=cn<=end_col: continue
                        raw=c.find('s:v',NS); val=raw.text if raw is not None else None
                        kind=c.get('t')
                        if kind=='s' and val is not None:val=self.strings[int(val)]
                        elif kind=='inlineStr':val=''.join(c.find('s:is',NS).itertext())
                        elif kind=='e':val=None
                        elif val is not None and kind not in ('str','b'):
                            try:val=float(val);val=int(val) if val.is_integer() else val
                            except ValueError: pass
                        while len(cells)<=cn-start_col:cells.append(None)
                        cells[cn-start_col]=val
                    result[rn-start_row]=cells
                row.clear()
        while result and not result[-1]:result.pop()
        return {'values':result}
