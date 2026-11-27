"""Combine screenshots into one labelled image for review."""
import os, sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame
pygame.init()

def sheet(files, out, cols=4, cell=300):
    imgs = []
    for f in files:
        im = pygame.image.load(f)
        w, h = im.get_size()
        s = cell / float(max(w, h))
        imgs.append((os.path.basename(f), pygame.transform.smoothscale(im, (int(w * s), int(h * s)))))
    rows = (len(imgs) + cols - 1) // cols
    S = pygame.Surface((cols * (cell + 10) + 10, rows * (cell + 30) + 10))
    S.fill((60, 60, 70))
    font = pygame.font.Font(None, 18)
    for i, (n, im) in enumerate(imgs):
        x = 10 + (i % cols) * (cell + 10)
        y = 10 + (i // cols) * (cell + 30)
        S.blit(im, (x, y))
        S.blit(font.render(n, True, (255, 255, 255)), (x, y + cell + 6))
    pygame.image.save(S, out)

if __name__ == "__main__":
    d = sys.argv[1]
    pat = sys.argv[2].split(",")
    files = sorted(os.path.join(d, f) for f in os.listdir(d) if any(p in f for p in pat))
    sheet(files, sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 4)
