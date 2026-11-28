"""Turn talk GIFs into light looping MP4 clips, and copy lab photographs into the site.

GIFs of 2-60 MB become MP4 clips of a few hundred KB that play like GIFs
(muted, looping, autoplay), each with a still poster image for slow connections.
Source folders are on Pankaj's Google Drive; this is run by hand when media change.

Run:  python pipeline/import_media.py
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "media"
TALKS = Path(r"D:\My Drive\PG MAIN\Norwich\Talks")
LABWEB = Path(r"D:\My Drive\PG MAIN\Norwich\UEA\4dlab website")
FF = imageio_ffmpeg.get_ffmpeg_exe()

# name: (source GIF, caption used by the site)
CLIPS = {
    "aortic-vortex": ("2023/BSCMR 2023/vortex.gif", "4D flow streamlines in the ascending aorta"),
    "four-chamber-flow": ("2024/BSCMR 2024/RXL820240112164307_movie.gif", "Blood flow through all four chambers, 4D flow MRI"),
    "lv-inflow-sax": ("2024/BSCMR 2024/RXL820240112164307_movies.gif", "Left ventricular filling seen in short axis"),
    "echo-strain": ("2024/BSCMR 2024/gls-ezgif.com-video-to-gif-converter.gif", "Echocardiographic strain with a bull's-eye map"),
    "mitral-inflow": ("2024/SCMR 2024 London/Recording 2024-01-14 at 11.49.56.gif", "Mitral inflow velocities by 4D flow"),
    "great-vessels": ("2024/SCMR 2024 London/Recording 2024-01-20 at 12.36.08.gif", "Pulmonary and aortic flow in 3D"),
    "great-vessels-2": ("2024/SCMR 2024 London/Recording 2024-01-20 at 16.43.13.gif", "Aortic and pulmonary streamlines"),
    "strain-three-chamber": ("2025/EACVI 2025/CMR Strain talk in arrythmias/RXL820240411141242_3ch.gif", "Feature-tracking strain, three-chamber view"),
    "strain-four-chamber": ("2025/EACVI 2025/CMR Strain talk in arrythmias/strain.img.gif", "Myocardial strain vectors in the four-chamber view"),
    "atrial-contours": ("2025/EACVI 2025/CMR VHD Arrhythmias/Recording 2025-12-07 at 10.49.20.gif", "Atrial and ventricular contours through the cycle"),
    "kinetic-energy-4ch": ("2025/Edwards Irvine/RXL820231014164913_4chheat.gif", "Kinetic energy of blood inside the heart"),
    "streamlines-4ch": ("2025/Edwards Irvine/RXL820231014164913_4chstream.gif", "Intracardiac streamlines, four-chamber view"),
    "kinetic-energy-sax": ("2025/Edwards Irvine/RXL820231014164913_ke.gif", "Kinetic energy maps through the left ventricle"),
    "aortic-stenosis-jet": ("2025/Edwards Irvine/lAS4.gif", "High-velocity jet in aortic stenosis"),
    "tricuspid-regurgitation": ("2025/Severe TR/Recording 2025-11-22 at 12.34.46.gif", "Tricuspid regurgitation quantified with 4D flow"),
    "right-heart-flow": ("2026/BSCMR Webinar/Recording 2026-10-19 at 14.51.30.gif", "Right heart inflow and outflow"),
    "right-atrial-flow": ("2026/BSCMR Webinar/Recording 2026-10-19 at 15.11.33.gif", "Right atrial flow"),
    "rv-outflow": ("2026/BSCMR Webinar/Recording 2026-10-19 at 15.16.00.gif", "Right ventricular outflow"),
    "rv-four-chamber": ("2026/CRF THT BOSTON/RV FLOW/Media/RXL820231014170447_movie4ch.gif", "Right ventricular flow, four-chamber view"),
    "pulmonary-flow-3d": ("2026/CRF THT BOSTON/RV FLOW/Media/Recording 2026-02-22 at 16.58.05.gif", "Pulmonary artery flow in 3D"),
    "whole-heart-flow": ("2026/CRF THT BOSTON/RV FLOW/Media/Recording 2026-02-22 at 17.54.46.gif", "Whole-heart 4D flow: aorta, pulmonary artery and both ventricles"),
    "whole-heart-flow-2": ("2026/CRF THT BOSTON/RV FLOW/Media/Recording 2026-02-22 at 18.19.15.gif", "Right and left heart streamlines"),
}

PHOTOS = {
    "team-collage.jpg": LABWEB / "4D_Lab_Team_Collage.png",
    "team-whole.jpg": Path(r"D:\My Drive\PG MAIN\Norwich\UEA\WHOLE TEAM 4DLAB AND NNUH.jpg"),
    "pankaj-garg.jpg": LABWEB / "team photos" / "Pankaj_PG2v2.jpg",
    "lab-1.jpg": LABWEB / "20230609_112003.jpg",
    "lab-2.jpg": LABWEB / "20230613_091841.jpg",
    "lab-3.jpg": LABWEB / "20241020_192842.jpg",
    "team-evening.jpg": ROOT / "source-photos" / "team-evening-bokeh.jpg",  # portrait treatment by photo_bokeh.py
    "london-valves-alex-gall.jpg": ROOT / "source-photos" / "london-valves-alex-gall.jpg",
}


def clip(name: str, src: Path) -> None:
    mp4, poster = OUT / f"{name}.mp4", OUT / f"{name}.webp"
    if mp4.exists() and poster.exists():
        return
    # Even dimensions, at most 960 px wide, H.264 for every browser, no audio.
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(src), "-movflags", "+faststart",
                    "-vf", "scale='trunc(min(960,iw)/2)*2':-2:flags=lanczos,format=yuv420p", "-an",
                    "-c:v", "libx264", "-crf", "26", "-preset", "slow", str(mp4)], check=True)
    im = Image.open(src)
    im.seek(min(3, getattr(im, "n_frames", 1) - 1))
    im = im.convert("RGB")
    im.thumbnail((960, 960))
    im.save(poster, "WEBP", quality=78)


def photo(name: str, src: Path, width: int = 1600) -> None:
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")  # phone photos carry their rotation in EXIF
    im.thumbnail((width, width))
    im.save(OUT / name, "JPEG", quality=82, optimize=True, progressive=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (rel, _) in CLIPS.items():
        src = TALKS / rel
        clip(name, src)
        print(f"{name}: {(OUT / (name + '.mp4')).stat().st_size // 1024} KB (from {src.stat().st_size // 1024} KB GIF)")
    for name, src in PHOTOS.items():
        if src.exists():
            photo(name, src)
    # photos from the old Weebly team page: square crop on the face (centred), 600 px
    for f in (ROOT / "source-photos" / "weebly").glob("*.*"):
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        w, h = im.size; side = min(w, h)
        im = im.crop(((w - side) // 2, 0, (w - side) // 2 + side, side)).resize((600, 600), Image.LANCZOS)
        im.save(OUT / f"head-{f.stem}.jpg", "JPEG", quality=84)
    heads = LABWEB / "team photos" / "headshots"
    for f in heads.glob("*.jp*g"):
        photo(f"head-{f.stem.lower()}.jpg", f, 600)
    print("photos done")


if __name__ == "__main__":
    main()
