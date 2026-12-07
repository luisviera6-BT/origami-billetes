"""Hojas de contacto para revisar el PDF (solo en /tmp)."""
import sys, os, subprocess, tempfile, glob
from PIL import Image
def main():
    pdf, first, last, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 45
    cols = int(sys.argv[6]) if len(sys.argv) > 6 else 4
    d = tempfile.mkdtemp(prefix='hoja-')
    subprocess.run(['pdftoppm', '-r', str(dpi), '-f', str(first), '-l', str(last), '-png', pdf, os.path.join(d, 'p')], check=True)
    fs = sorted(glob.glob(os.path.join(d, 'p-*.png')))
    ims = [Image.open(f) for f in fs]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    S = Image.new('RGB', (cols * w + (cols - 1) * 6, rows * h + (rows - 1) * 6), 'gray')
    for k, im in enumerate(ims):
        S.paste(im, ((k % cols) * (w + 6), (k // cols) * (h + 6)))
    S.save(out)
    for f in fs: os.remove(f)
    os.rmdir(d)


if __name__ == '__main__':
    main()
