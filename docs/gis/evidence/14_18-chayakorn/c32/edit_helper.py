import io, sys, json
def edit(p, pairs):
    t = io.open(p, encoding='utf-8', newline='').read()
    crlf = '\r\n' in t
    for a, b in pairs:
        if crlf: a, b = a.replace('\r\n', '\n').replace('\n', '\r\n'), b.replace('\r\n', '\n').replace('\n', '\r\n')
        n = t.count(a)
        assert n == 1, (p, a[:80], n)
        t = t.replace(a, b)
    io.open(p, 'w', encoding='utf-8', newline='').write(t)
