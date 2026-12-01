import subprocess, numpy as np, imageio_ffmpeg, sys
FF = imageio_ffmpeg.get_ffmpeg_exe()
D = r'C:\Users\javie\Desktop\Universidad\Master\master_2627\first_semester\ISE 571\final_project'
S = r'C:\Users\javie\AppData\Local\Temp\claude\51f8ceeb8f48680c\db5ed6fc-c1e5-44b8-8d1d-f54d03f50cd0\scratchpad\video'
FPS = 15
def frames(path, w, h):
    p = subprocess.Popen([FF, '-v', 'error', '-i', path, '-vf', f'fps={FPS},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    n = w*h*3
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
# screencast at 959x484 (half). gate bar box (closed) ~ x150-182, y218-224
sc = []
for f in frames(D + r'\screencast_4_rounds_3011.mp4', 959, 484):
    box = f[:, 55:115].astype(int)
    red = ((box[..., 1] > 160) & (box[..., 0] < 120) & (box[..., 2] < 160)).sum()
    sc.append(red)
np.save(S + r'\sc_sig.npy', np.array(sc))
if 'sc' in sys.argv: np.save(S + r'\sc_sig.npy', np.array(sc)); sys.exit()
# phone at 540x960. barrier box
ph = []
for f in frames(D + r'\Video móvil.mov', 540, 960):
    box = f[562:586, 285:322].astype(int)
    yel = ((box[..., 0] > 170) & (box[..., 1] > 160) & (box[..., 0] - box[..., 2] > 50)).mean()
    ph.append(yel)
np.save(S + r'\ph_sig.npy', np.array(ph))
print(len(sc), len(ph))
