"""Read-only comparison of complete decoded primary video/audio tracks, including timing."""
import hashlib
from fractions import Fraction
from materials import digest
from instance import require


def tracks(path):
    import av
    import numpy as np
    picture=hashlib.sha256()
    sound=hashlib.sha256()
    timing=hashlib.sha256()
    frames=samples=0
    start=None
    layout=None
    with av.open(str(path)) as container:
        require(container.streams.video,"Expected a video track")
        v=container.streams.video[0]
        a=container.streams.audio[0] if container.streams.audio else None
        streams=[v]+([a] if a else [])
        timing.update(str(v.average_rate).encode())
        audio_clock=hashlib.sha256()
        for packet in container.demux(*streams):
            for frame in packet.decode():
                stamp=None if frame.pts is None else frame.pts*frame.time_base
                if isinstance(frame,av.VideoFrame):
                    timing.update(f"{stamp}|".encode())
                    picture.update(f"{frame.width}x{frame.height}|".encode())
                    picture.update(frame.to_ndarray(format="rgb24").tobytes())
                    frames+=1
                else:
                    fmt=(frame.format.name,frame.layout.name,frame.sample_rate)
                    if layout!=fmt:
                        layout=fmt
                        sound.update(str(fmt).encode())
                    if samples==0:start=stamp
                    expected=None if start is None else start+Fraction(samples,frame.sample_rate)
                    if not samples or stamp!=expected:
                        audio_clock.update(f"{samples}@{stamp}|".encode())
                    values=frame.to_ndarray()
                    if frame.format.is_planar:values=values.T
                    sound.update(np.ascontiguousarray(values).tobytes())
                    samples+=frame.samples
    require(frames>0 and (a is None or samples>0),"Empty or undecodable primary track")
    return dict(frames=frames,samples=samples,video=picture.hexdigest(),timestamps=timing.hexdigest(),
                audio=sound.hexdigest() if samples else None,audio_clock=audio_clock.hexdigest() if samples else None)


def compare(left,right):
    before=[digest(p) for p in (left,right)]
    a=tracks(left)
    b=tracks(right)
    require(before==[digest(p) for p in (left,right)],"File changed during comparison")
    return dict(files=[str(p.resolve()) for p in (left,right)],sha256=before,identical_files=before[0]==before[1],
                frames=[a["frames"],b["frames"]],audio_samples=[a["samples"],b["samples"]],
                same_rgb24=a["video"]==b["video"],same_video_timing=a["timestamps"]==b["timestamps"],
                same_audio=(a["audio"]==b["audio"] if a["samples"] or b["samples"] else None),
                same_audio_timing=a["audio_clock"]==b["audio_clock"],same_primary_decode=a==b)
