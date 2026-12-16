# Checks that every quoted text and human_note of SRC-01/02/07 appears verbatim in the user's notes file
# (<gis-w7-work> is a placeholder for the local work folder; the notes file is not committed).
import csv, re, sys
sys.stdout.reconfigure(encoding='utf-8')
notes = open(r'<gis-w7-work>\c31-sources-notes.txt', encoding='utf-8').read()
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig', newline='')))
for r in rows:
    if r['id'] not in ('SRC-01', 'SRC-02', 'SRC-07'):
        continue
    quotes = re.findall(r'"([^"]+)"', r['quote'])
    print(r['id'], 'quotes', len(quotes), 'all-in-notes', all('"' + q + '"' in notes for q in quotes),
          'note-in-notes', ('สิ่งที่เจอ: ' + r['human_note']) in notes, '|', r['opened_by_human'], '|', r['url_if_known'][:60])
