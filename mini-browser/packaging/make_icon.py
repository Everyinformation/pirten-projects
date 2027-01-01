"""Generate a tiny valid XPM icon using only the standard library."""
from pathlib import Path

def make_icon(path='icons/minibrowser.xpm'):
    image=['16 16 2 1','  c None','. c #4055A5']
    for y in range(16): image.append(''.join('.' if 2 <= x <= 13 and 2 <= y <= 13 else ' ' for x in range(16)))
    p=Path(path); p.parent.mkdir(parents=True, exist_ok=True); p.write_text('/* XPM */\nstatic char * minibrowser_xpm[] = {\n' + ',\n'.join('"'+line+'"' for line in image) + '\n};\n', encoding='ascii')
if __name__ == '__main__': make_icon()
