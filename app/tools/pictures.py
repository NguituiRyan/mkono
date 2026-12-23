# The five flat pictures Meshy was given, made small for "How it's made".   python tools/pictures.py <folder with the *_meshy_input.png files>
import pathlib, sys
from PIL import Image
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(__file__).resolve().parent.parent / 'public' / 'made'
out.mkdir(parents=True, exist_ok=True)
for name in ('arm', 'chair', 'kettle', 'shosho', 'baraka'):
    with Image.open(src / f'{name}_meshy_input.png') as im:
        im = im.convert('RGB'); im.thumbnail((720, 760), Image.LANCZOS); to = out / f'{name}.webp'; im.save(to, quality=82, method=6)
    print(name, im.size, to.stat().st_size // 1024, 'KB')
